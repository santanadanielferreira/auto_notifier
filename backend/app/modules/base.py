from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional, Type

import httpx
from pydantic import BaseModel, Field


class ExecutionMode(str, Enum):
    HTTP = "http"
    BROWSER = "browser"


class CheckStatus(str, Enum):
    MATCH_FOUND = "MATCH_FOUND"
    NO_CHANGE = "NO_CHANGE"
    ACTION_REQUIRED = "ACTION_REQUIRED"
    ERROR = "ERROR"


class ModuleManifest(BaseModel):
    slug: str
    name: str
    description: str
    category: str = "general"
    accent_color: str = "#2563eb"
    execution_mode: ExecutionMode = ExecutionMode.HTTP
    default_interval_minutes: int = 60
    requires_auth_session: bool = False


@dataclass
class CheckContext:
    httpx_client: httpx.AsyncClient
    session_data: Dict[str, Any] = field(default_factory=dict)
    browser_semaphore: Optional[asyncio.Semaphore] = None


class CheckResult(BaseModel):
    status: CheckStatus
    summary: str
    new_state: Dict[str, Any] = Field(default_factory=dict)
    notification_title: Optional[str] = None
    notification_body: Optional[str] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
    error_message: Optional[str] = None


class BaseCheckModule(ABC):
    """Contrato base para todos os modulos de checagem de sites."""

    manifest: ModuleManifest
    config_model: Type[BaseModel]
    state_model: Type[BaseModel]

    @abstractmethod
    async def check(
        self,
        config: BaseModel,
        last_state: BaseModel,
        context: CheckContext,
    ) -> CheckResult:
        """Executa uma checagem unica e retorna CheckResult canonico."""
        raise NotImplementedError
