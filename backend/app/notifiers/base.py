from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional, Type

import httpx
from pydantic import BaseModel


class NotifierManifest(BaseModel):
    channel_type: str
    name: str
    description: str


class NotificationMessage(BaseModel):
    title: str
    body: str
    watcher_id: int | None = None
    watcher_name: str | None = None
    status: str | None = None
    recipient_override: Optional[str] = None


class BaseNotifier(ABC):
    """Contrato base para adaptadores de canais de notificacao."""

    manifest: NotifierManifest
    config_model: Type[BaseModel]

    @abstractmethod
    async def send(
        self,
        config: BaseModel,
        message: NotificationMessage,
        client: httpx.AsyncClient,
    ) -> None:
        """Envia uma notificacao usando a configuracao do canal."""
        raise NotImplementedError

    async def healthcheck(self, config: BaseModel, client: httpx.AsyncClient) -> bool:
        return True
