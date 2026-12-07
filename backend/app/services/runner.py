from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Callable, Optional

import httpx
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.crypto import decrypt_dict
from app.db.models import CheckRun, Watcher
from app.db.session import SessionLocal
from app.modules.base import CheckContext, CheckResult, CheckStatus, ExecutionMode
from app.modules.registry import ModuleRegistry, module_registry
from app.notifiers.base import NotificationMessage
from app.notifiers.registry import NotifierRegistry, notifier_registry

logger = logging.getLogger(__name__)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CheckRunner:
    """Executa um Watcher, persiste CheckRun/estado e dispara notificacoes."""

    def __init__(
        self,
        session_factory: Callable[[], Session] = SessionLocal,
        settings: Optional[Settings] = None,
        modules: ModuleRegistry = module_registry,
        notifiers: NotifierRegistry = notifier_registry,
        http_client_factory: Optional[Callable[[], httpx.AsyncClient]] = None,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings or get_settings()
        self._modules = modules
        self._notifiers = notifiers
        self._http_client_factory = http_client_factory
        self._browser_semaphore = asyncio.Semaphore(max(1, self._settings.MAX_CONCURRENT_BROWSERS))

    def _build_client(self) -> httpx.AsyncClient:
        if self._http_client_factory is not None:
            return self._http_client_factory()
        return httpx.AsyncClient(
            timeout=self._settings.HTTP_TIMEOUT_SECONDS,
            follow_redirects=True,
        )

    async def run_watcher(self, watcher_id: int) -> CheckRun:
        db = self._session_factory()
        started_at = utcnow()
        try:
            watcher = db.get(Watcher, watcher_id)
            if watcher is None:
                raise ValueError(f"Watcher {watcher_id} nao encontrado.")

            previous_status = watcher.status
            mod = self._modules.get(watcher.module_slug)
            config_obj = mod.config_model.model_validate(watcher.config_json or {})
            last_state_obj = mod.state_model.model_validate(watcher.last_state_json or {})
            session_data = decrypt_dict(watcher.session_data_encrypted, self._settings.SECRET_KEY)

            notified = False
            try:
                async with self._build_client() as client:
                    context = CheckContext(
                        httpx_client=client,
                        session_data=session_data,
                        browser_semaphore=self._browser_semaphore,
                    )
                    if mod.manifest.execution_mode == ExecutionMode.BROWSER:
                        async with self._browser_semaphore:
                            result = await mod.check(config_obj, last_state_obj, context)
                    else:
                        result = await mod.check(config_obj, last_state_obj, context)

                    should_notify = (
                        result.status == CheckStatus.MATCH_FOUND
                        or (
                            result.status == CheckStatus.ACTION_REQUIRED
                            and previous_status != CheckStatus.ACTION_REQUIRED.value
                        )
                    )
                    if should_notify:
                        notified = await self._dispatch_notifications(watcher, result, client)
            except Exception as exc:
                logger.exception("Falha ao executar watcher %s (%s)", watcher.id, watcher.name)
                result = CheckResult(
                    status=CheckStatus.ERROR,
                    summary=f"Erro na checagem: {exc}",
                    new_state=watcher.last_state_json or {},
                    error_message=str(exc),
                )

            finished_at = utcnow()
            duration_ms = max(0, int((finished_at - started_at).total_seconds() * 1000))

            watcher.last_run_at = finished_at
            watcher.last_summary = result.summary

            if result.status == CheckStatus.MATCH_FOUND:
                watcher.status = CheckStatus.MATCH_FOUND.value
                watcher.last_match_at = finished_at
                watcher.last_state_json = result.new_state
            elif result.status == CheckStatus.NO_CHANGE:
                watcher.status = "OK"
                if result.new_state:
                    watcher.last_state_json = result.new_state
            elif result.status == CheckStatus.ACTION_REQUIRED:
                watcher.status = CheckStatus.ACTION_REQUIRED.value
                if result.new_state:
                    watcher.last_state_json = result.new_state
            else:
                watcher.status = CheckStatus.ERROR.value

            run = CheckRun(
                watcher_id=watcher.id,
                started_at=started_at,
                finished_at=finished_at,
                duration_ms=duration_ms,
                status=result.status.value,
                summary=result.summary,
                notified=notified,
                error_message=result.error_message,
                payload_json=result.payload,
            )
            db.add(run)
            db.flush()

            self._prune_history(db, watcher.id)
            db.commit()
            db.refresh(run)
            return run
        finally:
            db.close()

    async def _dispatch_notifications(
        self,
        watcher: Watcher,
        result: CheckResult,
        client: httpx.AsyncClient,
    ) -> bool:
        active_channels = [ch for ch in watcher.channels if ch.is_active]
        if not active_channels:
            return False

        title = result.notification_title or f"[{watcher.name}] {result.status.value}"
        body = result.notification_body or result.summary
        msg = NotificationMessage(
            title=title,
            body=body,
            watcher_id=watcher.id,
            watcher_name=watcher.name,
            status=result.status.value,
        )

        sent_any = False
        for channel in active_channels:
            try:
                adapter = self._notifiers.get(channel.channel_type)
                raw_cfg = decrypt_dict(channel.config_encrypted, self._settings.SECRET_KEY)
                cfg_obj = adapter.config_model.model_validate(raw_cfg)
                await adapter.send(cfg_obj, msg, client)
                sent_any = True
            except Exception:
                logger.exception(
                    "Erro ao enviar notificacao no canal %s (%s) para watcher %s",
                    channel.id,
                    channel.name,
                    watcher.id,
                )
        return sent_any

    def _prune_history(self, db: Session, watcher_id: int) -> None:
        keep = max(1, self._settings.RUN_HISTORY_RETENTION)
        ids_to_keep = db.scalars(
            select(CheckRun.id)
            .where(CheckRun.watcher_id == watcher_id)
            .order_by(CheckRun.id.desc())
            .limit(keep)
        ).all()
        if len(ids_to_keep) >= keep:
            db.execute(
                delete(CheckRun).where(
                    CheckRun.watcher_id == watcher_id,
                    CheckRun.id.notin_(ids_to_keep),
                )
            )
