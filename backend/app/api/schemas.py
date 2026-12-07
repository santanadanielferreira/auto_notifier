from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class ModuleDescriptorOut(BaseModel):
    slug: str
    name: str
    description: str
    category: str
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
    channel_ids: List[int] = Field(default_factory=list)


class WatcherUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    config_json: Optional[Dict[str, Any]] = None
    schedule_type: Optional[Literal["interval", "cron"]] = None
    schedule_value: Optional[str] = Field(default=None, min_length=1, max_length=64)
    is_active: Optional[bool] = None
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
    status: str
    last_state_json: Dict[str, Any]
    last_summary: Optional[str]
    has_session_data: bool
    last_run_at: Optional[datetime]
    last_match_at: Optional[datetime]
    next_run_at: Optional[datetime] = None
    channel_ids: List[int]
    created_at: datetime
    updated_at: datetime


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
    created_at: datetime
    updated_at: datetime


class ChannelTestRequest(BaseModel):
    title: str = "Auto Notifier: Mensagem de Teste"
    body: str = "Canal configurado com sucesso! Voce recebera alertas aqui."


class CheckRunOut(BaseModel):
    id: int
    watcher_id: int
    watcher_name: Optional[str] = None
    started_at: datetime
    finished_at: datetime
    duration_ms: int
    status: str
    summary: str
    notified: bool
    error_message: Optional[str]
    payload_json: Dict[str, Any]
