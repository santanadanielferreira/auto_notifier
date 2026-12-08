from __future__ import annotations

import asyncio
import base64
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx
from apscheduler.triggers.cron import CronTrigger
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    WebSocket,
    status,
)
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import (
    ChannelCreate,
    ChannelOut,
    ChannelTestRequest,
    ChannelUpdate,
    CheckRunOut,
    LoginRequest,
    MarketplaceItemOut,
    ModuleDescriptorOut,
    NotifierDescriptorOut,
    PublicSubscribeRequest,
    PublicWatcherInfo,
    RenewLinkOut,
    SubscriberCreate,
    SubscriberOut,
    SubscriberUpdate,
    SubscriptionCreate,
    TokenResponse,
    WatcherCreate,
    WatcherOut,
    WatcherSessionUpdate,
    WatcherSubscriptionOut,
    WatcherUpdate,
)
from app.core.auth import (
    create_access_token,
    create_short_renew_code,
    require_admin,
    resolve_short_renew_code,
    verify_credentials,
)
from app.core.config import Settings, get_settings
from app.core.crypto import decrypt_dict, encrypt_dict
from app.db.models import (
    CheckRun,
    NotificationChannel,
    Subscriber,
    Watcher,
    WatcherSubscription,
)
from app.db.session import get_db
from app.modules.registry import module_registry
from app.notifiers.base import NotificationMessage
from app.notifiers.registry import notifier_registry
from app.services.live_session import handle_live_session_ws

router = APIRouter(prefix="/api")


def _normalize_phone(raw: str) -> str:
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) < 8:
        raise HTTPException(
            status_code=422,
            detail="Numero de telefone/WhatsApp invalido (use DDI+DDD+numero).",
        )
    return digits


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
    try:
        mod = module_registry.get(watcher.module_slug)
        schema = mod.config_model.model_json_schema()
        masked_cfg = _mask_secrets(schema, watcher.config_json or {})
    except KeyError:
        masked_cfg = watcher.config_json or {}

    return WatcherOut(
        id=watcher.id,
        name=watcher.name,
        module_slug=watcher.module_slug,
        config_json=masked_cfg,
        schedule_type=watcher.schedule_type,
        schedule_value=watcher.schedule_value,
        is_active=watcher.is_active,
        allow_public_signup=watcher.allow_public_signup,
        status=watcher.status,
        last_state_json=watcher.last_state_json or {},
        last_summary=watcher.last_summary,
        has_session_data=bool(watcher.session_data_encrypted),
        last_run_at=watcher.last_run_at,
        last_match_at=watcher.last_match_at,
        next_run_at=next_run_at,
        channel_ids=[ch.id for ch in watcher.channels],
        subscriptions_count=len(watcher.subscriptions),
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


def _sub_to_out(sub: WatcherSubscription) -> WatcherSubscriptionOut:
    return WatcherSubscriptionOut(
        id=sub.id,
        watcher_id=sub.watcher_id,
        subscriber_id=sub.subscriber_id,
        subscriber_name=sub.subscriber.name,
        subscriber_phone=sub.subscriber.phone,
        target_date=sub.target_date,
        preferred_posts=sub.preferred_posts,
        last_notified_value=sub.last_notified_value,
        is_active=sub.is_active,
        created_at=sub.created_at,
    )


# --- Public / Auth endpoints ---


@router.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@router.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, settings: Settings = Depends(get_settings)) -> TokenResponse:
    if not verify_credentials(payload.username, payload.password, settings):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario ou senha invalidos.",
        )
    token = create_access_token(
        subject=payload.username,
        secret_key=settings.SECRET_KEY,
        expires_minutes=settings.JWT_EXPIRE_HOURS * 60,
        purpose="admin",
    )
    return TokenResponse(access_token=token, username=payload.username)


@router.get("/auth/me")
def me(admin: Dict[str, Any] = Depends(require_admin)) -> Dict[str, str]:
    return {"username": str(admin.get("sub", "admin"))}


@router.get("/public/renew-code/{code}")
def resolve_renew_code(code: str) -> Dict[str, Any]:
    try:
        watcher_id, token = resolve_short_renew_code(code)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"watcher_id": watcher_id, "token": token}


def _to_public_info(watcher: Watcher) -> PublicWatcherInfo:
    try:
        mod = module_registry.get(watcher.module_slug)
        mod_name = mod.manifest.name
        desc = mod.manifest.description
        cat = mod.manifest.category
        color = mod.manifest.accent_color
    except KeyError:
        mod_name = watcher.module_slug
        desc = ""
        cat = "general"
        color = "#2563eb"

    return PublicWatcherInfo(
        id=watcher.id,
        name=watcher.name,
        module_slug=watcher.module_slug,
        module_name=mod_name,
        description=desc,
        category=cat,
        accent_color=color,
        status=watcher.status,
        last_summary=watcher.last_summary,
        last_run_at=watcher.last_run_at,
        subscriptions_count=len(watcher.subscriptions),
        allow_public_signup=watcher.allow_public_signup,
    )


@router.get("/public/marketplace", response_model=List[MarketplaceItemOut])
def get_public_marketplace(db: Session = Depends(get_db)) -> List[MarketplaceItemOut]:
    watchers = db.scalars(
        select(Watcher)
        .where(Watcher.is_active.is_(True), Watcher.allow_public_signup.is_(True))
        .order_by(Watcher.id.asc())
    ).all()
    return [MarketplaceItemOut(**_to_public_info(w).model_dump()) for w in watchers]


@router.get("/public/watchers/{watcher_id}", response_model=PublicWatcherInfo)
def get_public_watcher_info(watcher_id: int, db: Session = Depends(get_db)) -> PublicWatcherInfo:
    watcher = db.get(Watcher, watcher_id)
    if watcher is None or not watcher.allow_public_signup:
        raise HTTPException(status_code=404, detail="Inscricao publica nao disponivel para este monitoramento.")
    return _to_public_info(watcher)


@router.post("/public/watchers/{watcher_id}/subscribe", response_model=WatcherSubscriptionOut, status_code=status.HTTP_201_CREATED)
def public_subscribe(
    watcher_id: int,
    payload: PublicSubscribeRequest,
    db: Session = Depends(get_db),
) -> WatcherSubscriptionOut:
    watcher = db.get(Watcher, watcher_id)
    if watcher is None or not watcher.allow_public_signup:
        raise HTTPException(status_code=404, detail="Inscricao publica nao disponivel para este monitoramento.")

    phone = _normalize_phone(payload.phone)
    subscriber = db.scalar(select(Subscriber).where(Subscriber.phone == phone))
    if subscriber is None:
        subscriber = Subscriber(
            name=payload.name.strip(),
            phone=phone,
            email=payload.email,
            is_active=True,
        )
        db.add(subscriber)
        db.flush()
    else:
        subscriber.name = payload.name.strip()
        if payload.email is not None:
            subscriber.email = payload.email
        subscriber.is_active = True

    existing_sub = db.scalar(
        select(WatcherSubscription).where(
            WatcherSubscription.watcher_id == watcher_id,
            WatcherSubscription.subscriber_id == subscriber.id,
        )
    )
    if existing_sub is None:
        existing_sub = WatcherSubscription(
            watcher_id=watcher_id,
            subscriber_id=subscriber.id,
            target_date=payload.target_date,
            preferred_posts=payload.preferred_posts,
            is_active=True,
        )
        db.add(existing_sub)
    else:
        existing_sub.target_date = payload.target_date
        existing_sub.preferred_posts = payload.preferred_posts
        existing_sub.is_active = True

    db.commit()
    db.refresh(existing_sub)
    return _sub_to_out(existing_sub)


# --- Admin endpoints ---


@router.get("/modules", response_model=List[ModuleDescriptorOut])
def list_modules(_admin: Dict[str, Any] = Depends(require_admin)) -> List[dict]:
    return module_registry.list_modules()


@router.get("/notifiers", response_model=List[NotifierDescriptorOut])
def list_notifiers(_admin: Dict[str, Any] = Depends(require_admin)) -> List[dict]:
    return notifier_registry.list_notifiers()


@router.get("/watchers", response_model=List[WatcherOut])
def list_watchers(
    request: Request,
    db: Session = Depends(get_db),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> List[WatcherOut]:
    watchers = db.scalars(select(Watcher).order_by(Watcher.id.desc())).all()
    return [_watcher_to_out(w, request) for w in watchers]


@router.post("/watchers", response_model=WatcherOut, status_code=status.HTTP_201_CREATED)
def create_watcher(
    payload: WatcherCreate,
    request: Request,
    db: Session = Depends(get_db),
    _admin: Dict[str, Any] = Depends(require_admin),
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
        allow_public_signup=payload.allow_public_signup,
        channels=channels,
    )
    db.add(watcher)
    db.commit()
    db.refresh(watcher)

    scheduler = getattr(request.app.state, "scheduler", None)
    if scheduler:
        scheduler.sync_watcher(watcher)

    return _watcher_to_out(watcher, request)


@router.post("/watchers/seed-metro", response_model=List[WatcherOut])
def seed_metro_watchers(
    request: Request,
    db: Session = Depends(get_db),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> List[WatcherOut]:
    """Cria idempotentemente os 3 watchers do Metro SP (Azul, Lilas, Esmeralda) para o Marketplace."""
    metro_slugs = [
        "metro_linha_1_azul",
        "metro_linha_5_lilas",
        "metro_linha_9_esmeralda",
    ]
    active_channels = list(
        db.scalars(select(NotificationChannel).where(NotificationChannel.is_active.is_(True))).all()
    )
    existing_by_slug = {
        w.module_slug: w
        for w in db.scalars(select(Watcher).where(Watcher.module_slug.in_(metro_slugs))).all()
    }

    scheduler = getattr(request.app.state, "scheduler", None)
    result_watchers: List[Watcher] = []
    for slug in metro_slugs:
        if slug in existing_by_slug:
            w = existing_by_slug[slug]
            if not w.allow_public_signup:
                w.allow_public_signup = True
                db.commit()
                db.refresh(w)
            result_watchers.append(w)
            continue

        mod = module_registry.get(slug)
        cfg = mod.config_model.model_validate({})
        w = Watcher(
            name=mod.manifest.name,
            module_slug=slug,
            config_json=cfg.model_dump(mode="json"),
            schedule_type="interval",
            schedule_value=str(mod.manifest.default_interval_minutes),
            is_active=True,
            allow_public_signup=True,
            channels=active_channels,
        )
        db.add(w)
        db.commit()
        db.refresh(w)
        if scheduler:
            scheduler.sync_watcher(w)
        result_watchers.append(w)

    return [_watcher_to_out(w, request) for w in result_watchers]


@router.get("/watchers/{watcher_id}", response_model=WatcherOut)
def get_watcher(
    watcher_id: int,
    request: Request,
    db: Session = Depends(get_db),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> WatcherOut:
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
    _admin: Dict[str, Any] = Depends(require_admin),
) -> WatcherOut:
    watcher = db.get(Watcher, watcher_id)
    if watcher is None:
        raise HTTPException(status_code=404, detail="Watcher nao encontrado.")

    mod = module_registry.get(watcher.module_slug)

    if payload.name is not None:
        watcher.name = payload.name
    if payload.config_json is not None:
        schema = mod.config_model.model_json_schema()
        merged_cfg = _merge_masked_secrets(schema, watcher.config_json or {}, payload.config_json)
        try:
            validated_cfg = mod.config_model.model_validate(merged_cfg)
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
    if payload.allow_public_signup is not None:
        watcher.allow_public_signup = payload.allow_public_signup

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
def delete_watcher(
    watcher_id: int,
    request: Request,
    db: Session = Depends(get_db),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> None:
    watcher = db.get(Watcher, watcher_id)
    if watcher is None:
        raise HTTPException(status_code=404, detail="Watcher nao encontrado.")

    scheduler = getattr(request.app.state, "scheduler", None)
    if scheduler:
        scheduler.remove_watcher(watcher_id)

    db.delete(watcher)
    db.commit()


@router.post("/watchers/{watcher_id}/toggle", response_model=WatcherOut)
def toggle_watcher(
    watcher_id: int,
    request: Request,
    db: Session = Depends(get_db),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> WatcherOut:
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
    _admin: Dict[str, Any] = Depends(require_admin),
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


@router.get("/watchers/{watcher_id}/renew-link", response_model=RenewLinkOut)
def get_watcher_renew_link(
    watcher_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> RenewLinkOut:
    watcher = db.get(Watcher, watcher_id)
    if watcher is None:
        raise HTTPException(status_code=404, detail="Watcher nao encontrado.")

    code, token = create_short_renew_code(watcher_id, settings.SECRET_KEY, expires_minutes=30)
    url = f"{settings.PUBLIC_BASE_URL.rstrip('/')}/r/{code}"
    return RenewLinkOut(url=url, token=token)


@router.post("/watchers/{watcher_id}/run", response_model=CheckRunOut)
async def run_watcher_now(
    watcher_id: int,
    request: Request,
    db: Session = Depends(get_db),
    _admin: Dict[str, Any] = Depends(require_admin),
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


@router.websocket("/ws/watchers/{watcher_id}/live-session")
async def live_session_ws(
    websocket: WebSocket,
    watcher_id: int,
    token: str = Query(default=""),
    w: int = Query(default=1024),
    h: int = Query(default=768),
    settings: Settings = Depends(get_settings),
) -> None:
    runner = getattr(websocket.app.state, "runner", None)
    semaphore = runner._browser_semaphore if runner else asyncio.Semaphore(1)
    await handle_live_session_ws(
        websocket=websocket,
        watcher_id=watcher_id,
        token=token,
        width=w,
        height=h,
        settings=settings,
        browser_semaphore=semaphore,
    )


# --- Subscribers & Subscriptions ---


@router.get("/subscribers", response_model=List[SubscriberOut])
def list_subscribers(
    db: Session = Depends(get_db),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> List[SubscriberOut]:
    subs = db.scalars(select(Subscriber).order_by(Subscriber.id.desc())).all()
    return [
        SubscriberOut(
            id=s.id,
            name=s.name,
            phone=s.phone,
            email=s.email,
            is_active=s.is_active,
            created_at=s.created_at,
            updated_at=s.updated_at,
        )
        for s in subs
    ]


@router.post("/subscribers", response_model=SubscriberOut, status_code=status.HTTP_201_CREATED)
def create_subscriber(
    payload: SubscriberCreate,
    db: Session = Depends(get_db),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> SubscriberOut:
    phone = _normalize_phone(payload.phone)
    existing = db.scalar(select(Subscriber).where(Subscriber.phone == phone))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Ja existe um assinante cadastrado com este WhatsApp.")

    sub = Subscriber(
        name=payload.name.strip(),
        phone=phone,
        email=payload.email,
        is_active=payload.is_active,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return SubscriberOut(
        id=sub.id,
        name=sub.name,
        phone=sub.phone,
        email=sub.email,
        is_active=sub.is_active,
        created_at=sub.created_at,
        updated_at=sub.updated_at,
    )


@router.put("/subscribers/{subscriber_id}", response_model=SubscriberOut)
def update_subscriber(
    subscriber_id: int,
    payload: SubscriberUpdate,
    db: Session = Depends(get_db),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> SubscriberOut:
    sub = db.get(Subscriber, subscriber_id)
    if sub is None:
        raise HTTPException(status_code=404, detail="Assinante nao encontrado.")

    if payload.name is not None:
        sub.name = payload.name.strip()
    if payload.phone is not None:
        sub.phone = _normalize_phone(payload.phone)
    if payload.email is not None:
        sub.email = payload.email
    if payload.is_active is not None:
        sub.is_active = payload.is_active

    db.commit()
    db.refresh(sub)
    return SubscriberOut(
        id=sub.id,
        name=sub.name,
        phone=sub.phone,
        email=sub.email,
        is_active=sub.is_active,
        created_at=sub.created_at,
        updated_at=sub.updated_at,
    )


@router.delete("/subscribers/{subscriber_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subscriber(
    subscriber_id: int,
    db: Session = Depends(get_db),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> None:
    sub = db.get(Subscriber, subscriber_id)
    if sub is None:
        raise HTTPException(status_code=404, detail="Assinante nao encontrado.")
    db.delete(sub)
    db.commit()


@router.get("/watchers/{watcher_id}/subscriptions", response_model=List[WatcherSubscriptionOut])
def list_watcher_subscriptions(
    watcher_id: int,
    db: Session = Depends(get_db),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> List[WatcherSubscriptionOut]:
    watcher = db.get(Watcher, watcher_id)
    if watcher is None:
        raise HTTPException(status_code=404, detail="Watcher nao encontrado.")
    return [_sub_to_out(s) for s in watcher.subscriptions]


@router.post(
    "/watchers/{watcher_id}/subscriptions",
    response_model=WatcherSubscriptionOut,
    status_code=status.HTTP_201_CREATED,
)
def add_watcher_subscription(
    watcher_id: int,
    payload: SubscriptionCreate,
    db: Session = Depends(get_db),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> WatcherSubscriptionOut:
    watcher = db.get(Watcher, watcher_id)
    if watcher is None:
        raise HTTPException(status_code=404, detail="Watcher nao encontrado.")
    subscriber = db.get(Subscriber, payload.subscriber_id)
    if subscriber is None:
        raise HTTPException(status_code=404, detail="Assinante nao encontrado.")

    existing = db.scalar(
        select(WatcherSubscription).where(
            WatcherSubscription.watcher_id == watcher_id,
            WatcherSubscription.subscriber_id == payload.subscriber_id,
        )
    )
    if existing is not None:
        existing.target_date = payload.target_date
        existing.preferred_posts = payload.preferred_posts
        existing.is_active = payload.is_active
        db.commit()
        db.refresh(existing)
        return _sub_to_out(existing)

    sub = WatcherSubscription(
        watcher_id=watcher_id,
        subscriber_id=payload.subscriber_id,
        target_date=payload.target_date,
        preferred_posts=payload.preferred_posts,
        is_active=payload.is_active,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return _sub_to_out(sub)


@router.delete("/watchers/{watcher_id}/subscriptions/{subscription_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_watcher_subscription(
    watcher_id: int,
    subscription_id: int,
    db: Session = Depends(get_db),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> None:
    sub = db.get(WatcherSubscription, subscription_id)
    if sub is None or sub.watcher_id != watcher_id:
        raise HTTPException(status_code=404, detail="Inscricao nao encontrada.")
    db.delete(sub)
    db.commit()


# --- Channels & Runs ---


def _gowa_auth(settings: Settings):
    if ":" in settings.WA_BASIC_AUTH:
        user, pwd = settings.WA_BASIC_AUTH.split(":", 1)
        if user and pwd:
            return (user, pwd)
    return None


@router.get("/whatsapp/bridge/status")
async def get_whatsapp_bridge_status(
    settings: Settings = Depends(get_settings),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    base = settings.WA_BRIDGE_URL.rstrip("/")
    auth = _gowa_auth(settings)
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(f"{base}/devices", auth=auth)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Bridge WhatsApp indisponivel em {base}: {exc}",
        ) from exc

    devices = data.get("results") if isinstance(data.get("results"), list) else []
    connected = any(
        bool(d.get("jid")) or d.get("state") == "logged_in" or bool(d.get("is_logged_in"))
        for d in devices
        if isinstance(d, dict)
    )
    return {
        "connected": connected,
        "device_id": settings.WA_DEVICE_ID,
        "devices": devices,
    }


@router.post("/whatsapp/bridge/qr")
async def generate_whatsapp_bridge_qr(
    settings: Settings = Depends(get_settings),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    base = settings.WA_BRIDGE_URL.rstrip("/")
    auth = _gowa_auth(settings)
    device_id = settings.WA_DEVICE_ID or "default"

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            dev_resp = await client.get(f"{base}/devices", auth=auth)
            dev_resp.raise_for_status()
            dev_list = dev_resp.json().get("results")
            devices = dev_list if isinstance(dev_list, list) else []

            has_device = any(
                isinstance(d, dict)
                and (
                    d.get("id") == device_id
                    or d.get("device") == device_id
                    or d.get("device_id") == device_id
                )
                for d in devices
            )
            if not has_device:
                create_resp = await client.post(
                    f"{base}/devices",
                    json={"device_id": device_id},
                    auth=auth,
                )
                if create_resp.status_code not in (200, 201, 409):
                    create_resp.raise_for_status()

            login_resp = await client.get(
                f"{base}/app/login",
                headers={"X-Device-Id": device_id},
                auth=auth,
            )
            login_data = login_resp.json()
            code = str(login_data.get("code", "")).upper()
            message = str(login_data.get("message", "")).lower()
            if code == "ALREADY_LOGGED_IN" or "already logged in" in message:
                return {
                    "already_connected": True,
                    "device_id": device_id,
                    "qr_data_url": None,
                    "qr_duration": 0,
                }
            if login_resp.status_code >= 400:
                raise HTTPException(
                    status_code=502,
                    detail=login_data.get("message") or f"Erro GOWA HTTP {login_resp.status_code}",
                )

            results = login_data.get("results") if isinstance(login_data.get("results"), dict) else login_data
            qr_link = results.get("qr_link")
            qr_duration = int(results.get("qr_duration") or 30)
            if not qr_link:
                raise HTTPException(status_code=502, detail="GOWA nao retornou qr_link.")

            parsed = urlparse(str(qr_link))
            qr_path = parsed.path or f"/{str(qr_link).lstrip('/')}"
            if parsed.query:
                qr_path = f"{qr_path}?{parsed.query}"
            img_resp = await client.get(f"{base}{qr_path}", auth=auth)
            img_resp.raise_for_status()
            b64_png = base64.b64encode(img_resp.content).decode("ascii")
            return {
                "already_connected": False,
                "device_id": device_id,
                "qr_data_url": f"data:image/png;base64,{b64_png}",
                "qr_duration": qr_duration,
            }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Falha ao gerar QR Code na bridge WhatsApp: {exc}",
        ) from exc


@router.get("/channels", response_model=List[ChannelOut])
def list_channels(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> List[ChannelOut]:
    channels = db.scalars(select(NotificationChannel).order_by(NotificationChannel.id.desc())).all()
    return [_channel_to_out(ch, settings) for ch in channels]


@router.post("/channels", response_model=ChannelOut, status_code=status.HTTP_201_CREATED)
def create_channel(
    payload: ChannelCreate,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _admin: Dict[str, Any] = Depends(require_admin),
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
    _admin: Dict[str, Any] = Depends(require_admin),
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
    _admin: Dict[str, Any] = Depends(require_admin),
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
def delete_channel(
    channel_id: int,
    db: Session = Depends(get_db),
    _admin: Dict[str, Any] = Depends(require_admin),
) -> None:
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
    _admin: Dict[str, Any] = Depends(require_admin),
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
    _admin: Dict[str, Any] = Depends(require_admin),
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
