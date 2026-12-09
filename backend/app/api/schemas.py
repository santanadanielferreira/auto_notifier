from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Annotated, Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, PlainSerializer


def _serialize_utc_datetime(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.isoformat().replace("+00:00", "Z")


UtcDatetime = Annotated[
    datetime,
    PlainSerializer(_serialize_utc_datetime, return_type=str),
]


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str


class ModuleDescriptorOut(BaseModel):
    slug: str
    name: str
    description: str
    category: str
    accent_color: str = "#2563eb"
    execution_mode: str
    default_interval_minutes: int
    requires_auth_session: bool
    config_schema: Dict[str, Any]


class NotifierDescriptorOut(BaseModel):
    channel_type: str
    name: str
    description: str
    config_schema: Dict[str, Any]


class WatcherCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    module_slug: str = Field(min_length=1, max_length=80)
    config_json: Dict[str, Any] = Field(default_factory=dict)
    schedule_type: Literal["interval", "cron"] = "interval"
    schedule_value: str = Field(default="60", min_length=1, max_length=64)
    is_active: bool = True
    allow_public_signup: bool = False
    channel_ids: List[int] = Field(default_factory=list)


class WatcherUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    config_json: Optional[Dict[str, Any]] = None
    schedule_type: Optional[Literal["interval", "cron"]] = None
    schedule_value: Optional[str] = Field(default=None, min_length=1, max_length=64)
    is_active: Optional[bool] = None
    allow_public_signup: Optional[bool] = None
    channel_ids: Optional[List[int]] = None


class WatcherSessionUpdate(BaseModel):
    session_data: Dict[str, Any]


class WatcherOut(BaseModel):
    id: int
    name: str
    module_slug: str
    config_json: Dict[str, Any]
    schedule_type: str
    schedule_value: str
    is_active: bool
    allow_public_signup: bool
    status: str
    last_state_json: Dict[str, Any]
    last_summary: Optional[str]
    has_session_data: bool
    last_run_at: Optional[UtcDatetime]
    last_match_at: Optional[UtcDatetime]
    next_run_at: Optional[UtcDatetime] = None
    channel_ids: List[int]
    subscriptions_count: int = 0
    created_at: UtcDatetime
    updated_at: UtcDatetime


class PublicWatcherInfo(BaseModel):
    id: int
    name: str
    module_slug: str
    module_name: str
    description: str
    category: str
    accent_color: str = "#2563eb"
    status: str
    last_summary: Optional[str] = None
    last_run_at: Optional[UtcDatetime] = None
    subscriptions_count: int = 0
    allow_public_signup: bool


class MarketplaceItemOut(PublicWatcherInfo):
    pass


class RenewLinkOut(BaseModel):
    url: str
    token: str


class ChannelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    channel_type: str = Field(min_length=1, max_length=50)
    config: Dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True


class ChannelUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    config: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None


class ChannelOut(BaseModel):
    id: int
    name: str
    channel_type: str
    config: Dict[str, Any]
    is_active: bool
    created_at: UtcDatetime
    updated_at: UtcDatetime


class ChannelTestRequest(BaseModel):
    title: str = "Auto Notifier: Mensagem de Teste"
    body: str = "Canal configurado com sucesso! Voce recebera alertas aqui."


class CheckRunOut(BaseModel):
    id: int
    watcher_id: int
    watcher_name: Optional[str] = None
    started_at: UtcDatetime
    finished_at: UtcDatetime
    duration_ms: int
    status: str
    summary: str
    notified: bool
    error_message: Optional[str]
    payload_json: Dict[str, Any]


class SubscriberCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=8, max_length=32)
    email: Optional[str] = Field(default=None, max_length=180)
    is_active: bool = True


class SubscriberUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    phone: Optional[str] = Field(default=None, min_length=8, max_length=32)
    email: Optional[str] = Field(default=None, max_length=180)
    is_active: Optional[bool] = None


class SubscriberOut(BaseModel):
    id: int
    name: str
    phone: str
    email: Optional[str]
    is_active: bool
    created_at: UtcDatetime
    updated_at: UtcDatetime

class SubscriptionCreate(BaseModel):
    subscriber_id: int
    target_date: Optional[date] = None
    preferred_posts: Optional[str] = None
    is_active: bool = True


class PublicSubscribeRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=8, max_length=32)
    email: Optional[str] = Field(default=None, max_length=180)
    target_date: Optional[date] = None
    preferred_posts: Optional[str] = None


class WatcherSubscriptionOut(BaseModel):
    id: int
    watcher_id: int
    subscriber_id: int
    subscriber_name: str
    subscriber_phone: str
    target_date: Optional[date]
    preferred_posts: Optional[str]
    last_notified_value: Optional[str]
    is_active: bool
    created_at: UtcDatetime
