from __future__ import annotations

import asyncio
import time
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.modules.base import (
    BaseCheckModule,
    CheckContext,
    CheckResult,
    CheckStatus,
    ExecutionMode,
    ModuleManifest,
)

TRILHOS_AGORA_STATUS_URL = "https://api.trilhosagora.com.br/v1/status"
_CACHE_TTL_SECONDS = 25.0
_STATUS_CACHE: Dict[str, Tuple[float, List[Dict[str, Any]]]] = {}
_CACHE_LOCK = asyncio.Lock()


class MetroLineConfig(BaseModel):
    api_key: Optional[str] = Field(
        default=None,
        title="Chave API Trilhos Agora (opcional)",
        description="Se vazio, usa TRILHOS_AGORA_API_KEY configurada no servidor",
        json_schema_extra={"format": "password"},
    )
    ignore_closed_hours: bool = Field(
        default=True,
        title="Ignorar Operacao Encerrada (madrugada)",
        description="Nao dispara alerta quando a linha fecha no horario normal da madrugada",
    )
    notify_on_recovery: bool = Field(
        default=True,
        title="Avisar ao normalizar",
        description="Envia alerta quando a linha voltar para Operacao Normal apos um problema",
    )


class MetroLineState(BaseModel):
    last_status: Optional[str] = None
    last_description: Optional[str] = None
    had_incident: bool = False


def evaluate_line_status(
    line_data: Dict[str, Any],
    config: MetroLineConfig,
    prev_state: MetroLineState,
) -> CheckResult:
    """Compara o status atual da linha contra o estado anterior evitando spam."""
    rotulo = str(line_data.get("rotulo") or f"Linha {line_data.get('linha', '')}")
    status_text = str(line_data.get("status") or "").strip()
    descricao = str(line_data.get("descricao") or "").strip()
    operadora = str(line_data.get("operadora") or "Operadora")
    cor = str(line_data.get("cor") or "")
    line_num = line_data.get("linha")

    lowered = status_text.lower()
    is_normal = "normal" in lowered
    is_closed = "encerrada" in lowered or "fechada" in lowered

    base_payload: Dict[str, Any] = {
        "line_number": line_num,
        "line_name": rotulo,
        "line_status": status_text,
        "line_color": cor,
        "operator": operadora,
    }

    if is_closed and config.ignore_closed_hours:
        return CheckResult(
            status=CheckStatus.NO_CHANGE,
            summary=f"{rotulo}: {status_text} (horario de encerramento ignorado).",
            new_state=MetroLineState(
                last_status=status_text,
                last_description=descricao,
                had_incident=prev_state.had_incident,
            ).model_dump(mode="json"),
            payload=base_payload,
        )

    if not is_normal:
        changed = (
            status_text != (prev_state.last_status or "")
            or descricao != (prev_state.last_description or "")
        )
        incident_key = f"{status_text}|{descricao}"
        new_state = MetroLineState(
            last_status=status_text,
            last_description=descricao,
            had_incident=True,
        ).model_dump(mode="json")

        if changed:
            detail_line = f"Detalhes: {descricao}\n" if descricao else ""
            return CheckResult(
                status=CheckStatus.MATCH_FOUND,
                summary=f"{rotulo}: {status_text}" + (f" ({descricao})" if descricao else ""),
                new_state=new_state,
                notification_title=f"Alerta {rotulo}: {status_text}",
                notification_body=(
                    f"Linha: {rotulo} ({operadora})\n"
                    f"Situacao: {status_text}\n"
                    f"{detail_line}\n"
                    "Dados: Trilhos Agora (https://trilhosagora.com.br)"
                ),
                payload={**base_payload, "incident_key": incident_key},
            )

        return CheckResult(
            status=CheckStatus.NO_CHANGE,
            summary=f"{rotulo}: {status_text} (ja notificado).",
            new_state=new_state,
            payload={**base_payload, "incident_key": incident_key},
        )

    new_state = MetroLineState(
        last_status=status_text,
        last_description=descricao,
        had_incident=False,
    ).model_dump(mode="json")

    if prev_state.had_incident and config.notify_on_recovery:
        return CheckResult(
            status=CheckStatus.MATCH_FOUND,
            summary=f"{rotulo}: normalizada ({status_text}).",
            new_state=new_state,
            notification_title=f"{rotulo} normalizada",
            notification_body=(
                f"Linha: {rotulo} ({operadora})\n"
                f"Situacao: {status_text}\n\n"
                "Dados: Trilhos Agora (https://trilhosagora.com.br)"
            ),
            payload={**base_payload, "recovered": True, "incident_key": f"recovered|{status_text}"},
        )

    return CheckResult(
        status=CheckStatus.NO_CHANGE,
        summary=f"{rotulo}: {status_text}.",
        new_state=new_state,
        payload=base_payload,
    )


class _BaseMetroSpModule(BaseCheckModule):
    """Base para modulos de monitoramento de linhas de metro/trem de SP."""

    line_number: int
    config_model = MetroLineConfig
    state_model = MetroLineState

    async def _fetch_lines(self, api_key: str, context: CheckContext) -> List[Dict[str, Any]]:
        now = time.monotonic()
        async with _CACHE_LOCK:
            cached = _STATUS_CACHE.get(api_key)
            if cached is not None and (now - cached[0]) < _CACHE_TTL_SECONDS:
                return cached[1]

            response = await context.httpx_client.get(
                TRILHOS_AGORA_STATUS_URL,
                headers={"X-API-Key": api_key},
            )
            response.raise_for_status()
            data = response.json()
            lines = data.get("lines") if isinstance(data, dict) else None
            if not isinstance(lines, list):
                raise ValueError("Resposta inesperada da API Trilhos Agora.")
            _STATUS_CACHE[api_key] = (time.monotonic(), lines)
            return lines

    async def check(
        self,
        config: BaseModel,
        last_state: BaseModel,
        context: CheckContext,
    ) -> CheckResult:
        cfg = MetroLineConfig.model_validate(config)
        prev = MetroLineState.model_validate(last_state)

        api_key = (cfg.api_key or "").strip() or get_settings().TRILHOS_AGORA_API_KEY.strip()
        if not api_key:
            return CheckResult(
                status=CheckStatus.ERROR,
                summary="Chave da API Trilhos Agora nao configurada.",
                new_state=prev.model_dump(mode="json"),
                error_message="TRILHOS_AGORA_API_KEY ausente",
            )

        lines = await self._fetch_lines(api_key, context)
        line_data = next((item for item in lines if item.get("linha") == self.line_number), None)
        if line_data is None:
            return CheckResult(
                status=CheckStatus.ERROR,
                summary=f"Linha {self.line_number} nao encontrada na resposta da API.",
                new_state=prev.model_dump(mode="json"),
                error_message=f"Linha {self.line_number} ausente",
            )

        return evaluate_line_status(line_data, cfg, prev)


class MetroLinha1AzulModule(_BaseMetroSpModule):
    line_number = 1
    manifest = ModuleManifest(
        slug="metro_linha_1_azul",
        name="Linha 1 - Azul",
        description="Monitora problemas, velocidade reduzida e paralizacoes na Linha 1-Azul (Metro de SP).",
        category="transporte",
        accent_color="#005ba8",
        execution_mode=ExecutionMode.HTTP,
        default_interval_minutes=5,
        requires_auth_session=False,
    )


class MetroLinha5LilasModule(_BaseMetroSpModule):
    line_number = 5
    manifest = ModuleManifest(
        slug="metro_linha_5_lilas",
        name="Linha 5 - Lilas",
        description="Monitora problemas, velocidade reduzida e paralizacoes na Linha 5-Lilas (ViaMobilidade).",
        category="transporte",
        accent_color="#9b3fa8",
        execution_mode=ExecutionMode.HTTP,
        default_interval_minutes=5,
        requires_auth_session=False,
    )


class MetroLinha9EsmeraldaModule(_BaseMetroSpModule):
    line_number = 9
    manifest = ModuleManifest(
        slug="metro_linha_9_esmeralda",
        name="Linha 9 - Esmeralda",
        description="Monitora problemas, velocidade reduzida e paralizacoes na Linha 9-Esmeralda (ViaMobilidade).",
        category="transporte",
        accent_color="#39aa91",
        execution_mode=ExecutionMode.HTTP,
        default_interval_minutes=5,
        requires_auth_session=False,
    )
