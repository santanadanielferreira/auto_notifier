from __future__ import annotations

import asyncio
import hashlib
import logging
from datetime import date, datetime, timezone
from typing import Callable, Optional

import httpx
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.auth import create_short_renew_code
from app.core.config import Settings, get_settings
from app.core.crypto import decrypt_dict
from app.db.models import CheckRun, Watcher, WatcherSubscription
from app.db.session import SessionLocal
from app.modules.base import CheckContext, CheckResult, CheckStatus, ExecutionMode
from app.modules.registry import ModuleRegistry, module_registry
from app.notifiers.base import NotificationMessage
from app.notifiers.registry import NotifierRegistry, notifier_registry

logger = logging.getLogger(__name__)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CheckRunner:
    """Executa um Watcher, persiste CheckRun/estado e dispara notificacoes (admin e batch)."""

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
            batch_sent_count = 0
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

                    if (
                        result.status == CheckStatus.ACTION_REQUIRED
                        and previous_status != CheckStatus.ACTION_REQUIRED.value
                    ):
                        renew_code, _ = create_short_renew_code(
                            watcher.id,
                            self._settings.SECRET_KEY,
                            expires_minutes=30,
                        )
                        renew_url = f"{self._settings.PUBLIC_BASE_URL.rstrip('/')}/r/{renew_code}"
                        base_body = result.notification_body or result.summary
                        admin_result = result.model_copy(
                            update={
                                "notification_body": f"{base_body}\n\nRenove a sessao tocando no link abaixo:\n{renew_url}"
                            }
                        )
                        notified = await self._dispatch_notifications(watcher, admin_result, client)

                    elif result.status == CheckStatus.MATCH_FOUND or bool(
                        result.payload.get("earliest_date")
                    ):
                        if result.status == CheckStatus.MATCH_FOUND:
                            notified = await self._dispatch_notifications(watcher, result, client)

                        batch_sent_count = await self._dispatch_batch_subscribers(
                            watcher, result, client
                        )
                        if batch_sent_count > 0:
                            notified = True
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

            payload = dict(result.payload or {})
            if batch_sent_count > 0:
                payload["batch_notified_count"] = batch_sent_count

            run = CheckRun(
                watcher_id=watcher.id,
                started_at=started_at,
                finished_at=finished_at,
                duration_ms=duration_ms,
                status=result.status.value,
                summary=result.summary,
                notified=notified,
                error_message=result.error_message,
                payload_json=payload,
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
        recipient_override: Optional[str] = None,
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
            recipient_override=recipient_override,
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

    async def _dispatch_batch_subscribers(
        self,
        watcher: Watcher,
        result: CheckResult,
        client: httpx.AsyncClient,
    ) -> int:
        active_subs = [
            sub
            for sub in watcher.subscriptions
            if sub.is_active and sub.subscriber and sub.subscriber.is_active
        ]
        if not active_subs:
            return 0

        earliest_raw = result.payload.get("earliest_date")
        matched_post = str(result.payload.get("matched_post") or "").lower()
        raw_candidate = str(
            earliest_raw
            or result.payload.get("incident_key")
            or result.payload.get("line_status")
            or result.payload.get("lowest_value")
            or result.summary[:60]
        )
        if len(raw_candidate) > 64:
            digest = hashlib.sha1(raw_candidate.encode("utf-8")).hexdigest()[:16]
            candidate_value = f"{raw_candidate[:46]}-{digest}"
        else:
            candidate_value = raw_candidate

        earliest_date_obj: Optional[date] = None
        if isinstance(earliest_raw, str):
            try:
                earliest_date_obj = date.fromisoformat(earliest_raw)
            except ValueError:
                earliest_date_obj = None

        sent_count = 0
        for sub in active_subs:
            if not self._subscription_matches(sub, earliest_date_obj, matched_post, candidate_value, result.status):
                continue

            if sent_count > 0 and self._settings.BATCH_NOTIFICATION_DELAY_SECONDS > 0:
                await asyncio.sleep(self._settings.BATCH_NOTIFICATION_DELAY_SECONDS)

            sent = await self._dispatch_notifications(
                watcher,
                result,
                client,
                recipient_override=sub.subscriber.phone,
            )
            if sent:
                sub.last_notified_value = candidate_value
                sent_count += 1

        return sent_count

    def _subscription_matches(
        self,
        sub: WatcherSubscription,
        earliest_date_obj: Optional[date],
        matched_post: str,
        candidate_value: str,
        status: CheckStatus,
    ) -> bool:
        if sub.last_notified_value == candidate_value:
            return False

        if sub.target_date is not None and earliest_date_obj is not None:
            if earliest_date_obj >= sub.target_date:
                return False
        elif status != CheckStatus.MATCH_FOUND:
            return False

        if sub.preferred_posts and matched_post:
            wanted = [p.strip().lower() for p in sub.preferred_posts.split(",") if p.strip()]
            if wanted and not any(w in matched_post for w in wanted):
                return False

        return True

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
