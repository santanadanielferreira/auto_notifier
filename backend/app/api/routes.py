from __future__ import annotations

from typing import Any, Dict, List, Optional

import httpx
from apscheduler.triggers.cron import CronTrigger
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import (
    ChannelCreate,
    ChannelOut,
    ChannelTestRequest,
    ChannelUpdate,
    CheckRunOut,
    ModuleDescriptorOut,
    NotifierDescriptorOut,
    WatcherCreate,
    WatcherOut,
    WatcherSessionUpdate,
    WatcherUpdate,
)
from app.core.config import Settings, get_settings
from app.core.crypto import decrypt_dict, encrypt_dict
from app.db.models import CheckRun, NotificationChannel, Watcher
from app.db.session import get_db
from app.modules.registry import module_registry
from app.notifiers.base import NotificationMessage
from app.notifiers.registry import notifier_registry

router = APIRouter(prefix="/api")


def _mask_secrets(schema: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
    props = schema.get("properties", {})
    masked: Dict[str, Any] = {}
    for key, value in data.items():
        prop_meta = props.get(key, {})
        is_secret = prop_meta.get("format") == "password"
        if is_secret and isinstance(value, str) and value:
            masked[key] = "********"
        else:
            masked[key] = value
    return masked


def _merge_masked_secrets(
    schema: Dict[str, Any],
    existing: Dict[str, Any],
    incoming: Dict[str, Any],
) -> Dict[str, Any]:
    props = schema.get("properties", {})
    merged = dict(incoming)
    for key, prop_meta in props.items():
        if prop_meta.get("format") == "password" and merged.get(key) == "********":
            if key in existing:
                merged[key] = existing[key]
    return merged


def _validate_schedule(schedule_type: str, schedule_value: str) -> None:
    if schedule_type == "interval":
        try:
            minutes = int(schedule_value)
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail="schedule_value deve ser um numero inteiro de minutos para tipo 'interval'.",
            ) from exc
        if minutes < 1:
            raise HTTPException(status_code=422, detail="Intervalo minimo e de 1 minuto.")
    elif schedule_type == "cron":
        try:
            CronTrigger.from_crontab(schedule_value.strip())
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=f"Expressao cron invalida: {exc}") from exc


def _watcher_to_out(watcher: Watcher, request: Request) -> WatcherOut:
    scheduler = getattr(request.app.state, "scheduler", None)
    next_run_at = scheduler.get_next_run_at(watcher.id) if scheduler else None
    return WatcherOut(
        id=watcher.id,
        name=watcher.name,
        module_slug=watcher.module_slug,
        config_json=watcher.config_json or {},
        schedule_type=watcher.schedule_type,
        schedule_value=watcher.schedule_value,
        is_active=watcher.is_active,
        status=watcher.status,
        last_state_json=watcher.last_state_json or {},
        last_summary=watcher.last_summary,
        has_session_data=bool(watcher.session_data_encrypted),
        last_run_at=watcher.last_run_at,
        last_match_at=watcher.last_match_at,
        next_run_at=next_run_at,
        channel_ids=[ch.id for ch in watcher.channels],
        created_at=watcher.created_at,
        updated_at=watcher.updated_at,
    )


def _channel_to_out(channel: NotificationChannel, settings: Settings) -> ChannelOut:
    notifier = notifier_registry.get(channel.channel_type)
    raw = decrypt_dict(channel.config_encrypted, settings.SECRET_KEY)
    schema = notifier.config_model.model_json_schema()
    return ChannelOut(
        id=channel.id,
        name=channel.name,
        channel_type=channel.channel_type,
        config=_mask_secrets(schema, raw),
        is_active=channel.is_active,
        created_at=channel.created_at,
        updated_at=channel.updated_at,
    )


@router.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@router.get("/modules", response_model=List[ModuleDescriptorOut])
def list_modules() -> List[dict]:
    return module_registry.list_modules()


@router.get("/notifiers", response_model=List[NotifierDescriptorOut])
def list_notifiers() -> List[dict]:
    return notifier_registry.list_notifiers()


@router.get("/watchers", response_model=List[WatcherOut])
def list_watchers(request: Request, db: Session = Depends(get_db)) -> List[WatcherOut]:
    watchers = db.scalars(select(Watcher).order_by(Watcher.id.desc())).all()
    return [_watcher_to_out(w, request) for w in watchers]


@router.post("/watchers", response_model=WatcherOut, status_code=status.HTTP_201_CREATED)
def create_watcher(
    payload: WatcherCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> WatcherOut:
    try:
        mod = module_registry.get(payload.module_slug)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    try:
        validated_cfg = mod.config_model.model_validate(payload.config_json)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc

    _validate_schedule(payload.schedule_type, payload.schedule_value)

    channels: List[NotificationChannel] = []
    if payload.channel_ids:
        channels = list(
            db.scalars(
                select(NotificationChannel).where(NotificationChannel.id.in_(payload.channel_ids))
            ).all()
        )
        if len(channels) != len(set(payload.channel_ids)):
            raise HTTPException(status_code=404, detail="Um ou mais canais informados nao existem.")

    watcher = Watcher(
        name=payload.name,
        module_slug=payload.module_slug,
        config_json=validated_cfg.model_dump(mode="json"),
        schedule_type=payload.schedule_type,
        schedule_value=payload.schedule_value,
        is_active=payload.is_active,
        channels=channels,
    )
    db.add(watcher)
    db.commit()
    db.refresh(watcher)

    scheduler = getattr(request.app.state, "scheduler", None)
    if scheduler:
        scheduler.sync_watcher(watcher)

    return _watcher_to_out(watcher, request)


@router.get("/watchers/{watcher_id}", response_model=WatcherOut)
def get_watcher(watcher_id: int, request: Request, db: Session = Depends(get_db)) -> WatcherOut:
    watcher = db.get(Watcher, watcher_id)
    if watcher is None:
        raise HTTPException(status_code=404, detail="Watcher nao encontrado.")
    return _watcher_to_out(watcher, request)


@router.put("/watchers/{watcher_id}", response_model=WatcherOut)
def update_watcher(
    watcher_id: int,
    payload: WatcherUpdate,
    request: Request,
    db: Session = Depends(get_db),
) -> WatcherOut:
    watcher = db.get(Watcher, watcher_id)
    if watcher is None:
        raise HTTPException(status_code=404, detail="Watcher nao encontrado.")

    mod = module_registry.get(watcher.module_slug)

    if payload.name is not None:
        watcher.name = payload.name
    if payload.config_json is not None:
        try:
            validated_cfg = mod.config_model.model_validate(payload.config_json)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors()) from exc
        watcher.config_json = validated_cfg.model_dump(mode="json")

    new_type = payload.schedule_type or watcher.schedule_type
    new_val = payload.schedule_value or watcher.schedule_value
    _validate_schedule(new_type, new_val)
    watcher.schedule_type = new_type
    watcher.schedule_value = new_val

    if payload.is_active is not None:
        watcher.is_active = payload.is_active

    if payload.channel_ids is not None:
        channels = list(
            db.scalars(
                select(NotificationChannel).where(NotificationChannel.id.in_(payload.channel_ids))
            ).all()
        )
        if len(channels) != len(set(payload.channel_ids)):
            raise HTTPException(status_code=404, detail="Um ou mais canais informados nao existem.")
        watcher.channels = channels

    db.commit()
    db.refresh(watcher)

    scheduler = getattr(request.app.state, "scheduler", None)
    if scheduler:
        scheduler.sync_watcher(watcher)

    return _watcher_to_out(watcher, request)


@router.delete("/watchers/{watcher_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_watcher(watcher_id: int, request: Request, db: Session = Depends(get_db)) -> None:
    watcher = db.get(Watcher, watcher_id)
    if watcher is None:
        raise HTTPException(status_code=404, detail="Watcher nao encontrado.")

    scheduler = getattr(request.app.state, "scheduler", None)
    if scheduler:
        scheduler.remove_watcher(watcher_id)

    db.delete(watcher)
    db.commit()


@router.post("/watchers/{watcher_id}/toggle", response_model=WatcherOut)
def toggle_watcher(watcher_id: int, request: Request, db: Session = Depends(get_db)) -> WatcherOut:
    watcher = db.get(Watcher, watcher_id)
    if watcher is None:
        raise HTTPException(status_code=404, detail="Watcher nao encontrado.")

    watcher.is_active = not watcher.is_active
    db.commit()
    db.refresh(watcher)

    scheduler = getattr(request.app.state, "scheduler", None)
    if scheduler:
        scheduler.sync_watcher(watcher)

    return _watcher_to_out(watcher, request)


@router.put("/watchers/{watcher_id}/session", response_model=WatcherOut)
def update_watcher_session(
    watcher_id: int,
    payload: WatcherSessionUpdate,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WatcherOut:
    watcher = db.get(Watcher, watcher_id)
    if watcher is None:
        raise HTTPException(status_code=404, detail="Watcher nao encontrado.")

    watcher.session_data_encrypted = encrypt_dict(payload.session_data, settings.SECRET_KEY)
    if watcher.status == "ACTION_REQUIRED":
        watcher.status = "IDLE"
    db.commit()
    db.refresh(watcher)
    return _watcher_to_out(watcher, request)


@router.post("/watchers/{watcher_id}/run", response_model=CheckRunOut)
async def run_watcher_now(
    watcher_id: int,
    request: Request,
    db: Session = Depends(get_db),
) -> CheckRunOut:
    watcher = db.get(Watcher, watcher_id)
    if watcher is None:
        raise HTTPException(status_code=404, detail="Watcher nao encontrado.")

    runner = request.app.state.runner
    run = await runner.run_watcher(watcher_id)
    return CheckRunOut(
        id=run.id,
        watcher_id=run.watcher_id,
        watcher_name=watcher.name,
        started_at=run.started_at,
        finished_at=run.finished_at,
        duration_ms=run.duration_ms,
        status=run.status,
        summary=run.summary,
        notified=run.notified,
        error_message=run.error_message,
        payload_json=run.payload_json or {},
    )


@router.get("/channels", response_model=List[ChannelOut])
def list_channels(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> List[ChannelOut]:
    channels = db.scalars(select(NotificationChannel).order_by(NotificationChannel.id.desc())).all()
    return [_channel_to_out(ch, settings) for ch in channels]


@router.post("/channels", response_model=ChannelOut, status_code=status.HTTP_201_CREATED)
def create_channel(
    payload: ChannelCreate,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ChannelOut:
    try:
        notifier = notifier_registry.get(payload.channel_type)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    try:
        validated_cfg = notifier.config_model.model_validate(payload.config)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc

    encrypted = encrypt_dict(validated_cfg.model_dump(mode="json"), settings.SECRET_KEY)
    channel = NotificationChannel(
        name=payload.name,
        channel_type=payload.channel_type,
        config_encrypted=encrypted,
        is_active=payload.is_active,
    )
    db.add(channel)
    db.commit()
    db.refresh(channel)
    return _channel_to_out(channel, settings)


@router.get("/channels/{channel_id}", response_model=ChannelOut)
def get_channel(
    channel_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ChannelOut:
    channel = db.get(NotificationChannel, channel_id)
    if channel is None:
        raise HTTPException(status_code=404, detail="Canal nao encontrado.")
    return _channel_to_out(channel, settings)


@router.put("/channels/{channel_id}", response_model=ChannelOut)
def update_channel(
    channel_id: int,
    payload: ChannelUpdate,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ChannelOut:
    channel = db.get(NotificationChannel, channel_id)
    if channel is None:
        raise HTTPException(status_code=404, detail="Canal nao encontrado.")

    notifier = notifier_registry.get(channel.channel_type)
    if payload.name is not None:
        channel.name = payload.name
    if payload.is_active is not None:
        channel.is_active = payload.is_active
    if payload.config is not None:
        existing_cfg = decrypt_dict(channel.config_encrypted, settings.SECRET_KEY)
        schema = notifier.config_model.model_json_schema()
        merged = _merge_masked_secrets(schema, existing_cfg, payload.config)
        try:
            validated_cfg = notifier.config_model.model_validate(merged)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors()) from exc
        channel.config_encrypted = encrypt_dict(
            validated_cfg.model_dump(mode="json"),
            settings.SECRET_KEY,
        )

    db.commit()
    db.refresh(channel)
    return _channel_to_out(channel, settings)


@router.delete("/channels/{channel_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_channel(channel_id: int, db: Session = Depends(get_db)) -> None:
    channel = db.get(NotificationChannel, channel_id)
    if channel is None:
        raise HTTPException(status_code=404, detail="Canal nao encontrado.")
    db.delete(channel)
    db.commit()


@router.post("/channels/{channel_id}/test")
async def test_channel(
    channel_id: int,
    payload: ChannelTestRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Dict[str, str]:
    channel = db.get(NotificationChannel, channel_id)
    if channel is None:
        raise HTTPException(status_code=404, detail="Canal nao encontrado.")

    notifier = notifier_registry.get(channel.channel_type)
    raw_cfg = decrypt_dict(channel.config_encrypted, settings.SECRET_KEY)
    cfg_obj = notifier.config_model.model_validate(raw_cfg)
    msg = NotificationMessage(title=payload.title, body=payload.body, status="TEST")

    try:
        async with httpx.AsyncClient(timeout=settings.HTTP_TIMEOUT_SECONDS) as client:
            await notifier.send(cfg_obj, msg, client)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao enviar teste: {exc}") from exc

    return {"status": "sent"}


@router.get("/runs", response_model=List[CheckRunOut])
def list_runs(
    watcher_id: Optional[int] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[CheckRunOut]:
    stmt = (
        select(CheckRun, Watcher.name)
        .join(Watcher, Watcher.id == CheckRun.watcher_id)
        .order_by(CheckRun.id.desc())
        .limit(limit)
    )
    if watcher_id is not None:
        stmt = stmt.where(CheckRun.watcher_id == watcher_id)

    rows = db.execute(stmt).all()
    return [
        CheckRunOut(
            id=run.id,
            watcher_id=run.watcher_id,
            watcher_name=watcher_name,
            started_at=run.started_at,
            finished_at=run.finished_at,
            duration_ms=run.duration_ms,
            status=run.status,
            summary=run.summary,
            notified=run.notified,
            error_message=run.error_message,
            payload_json=run.payload_json or {},
        )
        for run, watcher_name in rows
    ]
