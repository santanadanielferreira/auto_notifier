from __future__ import annotations

from typing import Optional

import httpx
from pydantic import BaseModel, Field

from app.notifiers.base import BaseNotifier, NotificationMessage, NotifierManifest


class WebhookConfig(BaseModel):
    url: str = Field(
        title="URL do Webhook",
        description="Endpoint HTTP que recebera POST JSON com o alerta",
        min_length=8,
    )
    bearer_token: Optional[str] = Field(
        default=None,
        title="Bearer Token (opcional)",
        description="Enviado no header Authorization: Bearer <token>",
        json_schema_extra={"format": "password"},
    )


class WebhookNotifier(BaseNotifier):
    """Envia alertas via POST JSON generico (util para integracoes futuras e testes)."""

    manifest = NotifierManifest(
        channel_type="webhook",
        name="Webhook HTTP",
        description="Dispara um POST JSON para qualquer URL externa ou automacao.",
    )
    config_model = WebhookConfig

    async def send(
        self,
        config: BaseModel,
        message: NotificationMessage,
        client: httpx.AsyncClient,
    ) -> None:
        cfg = WebhookConfig.model_validate(config)
        headers = {"Content-Type": "application/json"}
        if cfg.bearer_token:
            headers["Authorization"] = f"Bearer {cfg.bearer_token}"

        response = await client.post(
            cfg.url,
            json=message.model_dump(mode="json"),
            headers=headers,
        )
        response.raise_for_status()
