from __future__ import annotations

from typing import Literal, Optional

import httpx
from pydantic import BaseModel, Field, model_validator

from app.notifiers.base import BaseNotifier, NotificationMessage, NotifierManifest


class WhatsAppConfig(BaseModel):
    driver: Literal["whatsmeow", "meta_cloud"] = Field(
        default="whatsmeow",
        title="Driver WhatsApp",
        description="whatsmeow (container gratuito) ou meta_cloud (API oficial da Meta)",
    )
    recipient_phone: str = Field(
        title="Numero Destino (com DDI/DDD)",
        description="Ex: 5511999999999 (somente digitos)",
        min_length=8,
    )
    base_url: str = Field(
        default="http://whatsapp:3000",
        title="URL da Bridge (whatsmeow)",
        description="Endereco HTTP do container go-whatsapp-web-multidevice",
    )
    basic_auth_user: Optional[str] = Field(
        default=None,
        title="Usuario Basic Auth (opcional)",
        description="Usuario caso a bridge whatsmeow tenha autenticacao",
    )
    basic_auth_password: Optional[str] = Field(
        default=None,
        title="Senha Basic Auth (opcional)",
        description="Senha da bridge whatsmeow",
        json_schema_extra={"format": "password"},
    )
    meta_phone_number_id: Optional[str] = Field(
        default=None,
        title="Meta Phone Number ID",
        description="Obrigatorio apenas para driver meta_cloud",
    )
    meta_access_token: Optional[str] = Field(
        default=None,
        title="Meta Access Token",
        description="Token Bearer da API oficial do WhatsApp",
        json_schema_extra={"format": "password"},
    )
    meta_template_name: Optional[str] = Field(
        default=None,
        title="Template Utility Meta (opcional)",
        description="Se informado, envia via template aprovado em vez de texto livre",
    )
    meta_template_language: str = Field(
        default="pt_BR",
        title="Idioma do Template Meta",
        description="Codigo do idioma do template (ex: pt_BR)",
    )

    @model_validator(mode="after")
    def validate_driver_fields(self) -> "WhatsAppConfig":
        if self.driver == "whatsmeow" and not self.base_url:
            raise ValueError("base_url e obrigatorio quando driver='whatsmeow'.")
        if self.driver == "meta_cloud":
            if not self.meta_phone_number_id or not self.meta_access_token:
                raise ValueError(
                    "meta_phone_number_id e meta_access_token sao obrigatorios quando driver='meta_cloud'."
                )
        return self


class WhatsAppNotifier(BaseNotifier):
    """Envia alertas via WhatsApp (container local whatsmeow ou Meta Cloud API)."""

    manifest = NotifierManifest(
        channel_type="whatsapp",
        name="WhatsApp",
        description="Envia alertas via bridge local whatsmeow (custo zero) ou Meta WhatsApp Cloud API.",
    )
    config_model = WhatsAppConfig

    async def send(
        self,
        config: BaseModel,
        message: NotificationMessage,
        client: httpx.AsyncClient,
    ) -> None:
        cfg = WhatsAppConfig.model_validate(config)
        text = f"*{message.title}*\n\n{message.body}"
        target_phone = (message.recipient_override or cfg.recipient_phone).strip().lstrip("+")

        if cfg.driver == "whatsmeow":
            await self._send_whatsmeow(cfg, target_phone, text, client)
        else:
            await self._send_meta_cloud(cfg, target_phone, message, text, client)

    async def _send_whatsmeow(
        self,
        cfg: WhatsAppConfig,
        phone: str,
        text: str,
        client: httpx.AsyncClient,
    ) -> None:
        url = f"{cfg.base_url.rstrip('/')}/send/message"
        auth = None
        if cfg.basic_auth_user and cfg.basic_auth_password:
            auth = (cfg.basic_auth_user, cfg.basic_auth_password)

        response = await client.post(
            url,
            json={"phone": phone, "message": text},
            auth=auth,
        )
        response.raise_for_status()

    async def _send_meta_cloud(
        self,
        cfg: WhatsAppConfig,
        phone: str,
        message: NotificationMessage,
        text: str,
        client: httpx.AsyncClient,
    ) -> None:
        url = f"https://graph.facebook.com/v21.0/{cfg.meta_phone_number_id}/messages"
        headers = {"Authorization": f"Bearer {cfg.meta_access_token}"}

        if cfg.meta_template_name:
            payload = {
                "messaging_product": "whatsapp",
                "to": phone,
                "type": "template",
                "template": {
                    "name": cfg.meta_template_name,
                    "language": {"code": cfg.meta_template_language},
                    "components": [
                        {
                            "type": "body",
                            "parameters": [
                                {"type": "text", "text": message.title[:100]},
                                {"type": "text", "text": message.body[:500]},
                            ],
                        }
                    ],
                },
            }
        else:
            payload = {
                "messaging_product": "whatsapp",
                "to": phone,
                "type": "text",
                "text": {"preview_url": False, "body": text},
            }

        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
