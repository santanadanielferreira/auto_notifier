from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.modules.base import (
    BaseCheckModule,
    CheckContext,
    CheckResult,
    CheckStatus,
    ExecutionMode,
    ModuleManifest,
)


class HttpMonitorConfig(BaseModel):
    url: str = Field(
        title="URL Alvo",
        description="Endereco HTTP ou HTTPS a ser monitorado",
        min_length=8,
    )
    check_mode: Literal["keyword_present", "keyword_absent", "price_below"] = Field(
        default="keyword_present",
        title="Modo de Verificacao",
        description="Presenca/ausencia de texto ou valor numerico abaixo do alvo",
    )
    keyword: Optional[str] = Field(
        default=None,
        title="Texto / Palavra-chave",
        description="Usado nos modos keyword_present e keyword_absent",
    )
    price_regex: str = Field(
        default=r"R\$\s*([\d.,]+)",
        title="Regex de Preco / Numero",
        description="Deve ter um grupo de captura numerico para modo price_below",
    )
    target_max_value: Optional[float] = Field(
        default=None,
        title="Valor Maximo Alvo",
        description="Dispara alerta quando o numero extraido for menor ou igual a este valor",
    )


class HttpMonitorState(BaseModel):
    last_matched: bool = False
    last_best_value: Optional[float] = None


def _parse_number(raw: str) -> float:
    cleaned = raw.strip().replace(" ", "")
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    return float(cleaned)


class HttpMonitorModule(BaseCheckModule):
    """Monitor HTTP leve para palavras-chave ou limites numericos (ex: preco de passagem)."""

    manifest = ModuleManifest(
        slug="http_monitor",
        name="Monitor HTTP (Texto ou Preco)",
        description="Consulta URLs HTTP e alerta quando encontra palavra-chave ou valor abaixo do limite.",
        category="geral",
        accent_color="#0f766e",
        execution_mode=ExecutionMode.HTTP,
        default_interval_minutes=60,
        requires_auth_session=False,
    )
    config_model = HttpMonitorConfig
    state_model = HttpMonitorState

    async def check(
        self,
        config: BaseModel,
        last_state: BaseModel,
        context: CheckContext,
    ) -> CheckResult:
        cfg = HttpMonitorConfig.model_validate(config)
        prev = HttpMonitorState.model_validate(last_state)

        response = await context.httpx_client.get(cfg.url)
        if response.status_code in (401, 403):
            return CheckResult(
                status=CheckStatus.ACTION_REQUIRED,
                summary=f"Site retornou HTTP {response.status_code}; autenticacao ou revisao manual necessaria.",
                new_state=prev.model_dump(mode="json"),
                notification_title="Acao necessaria no monitor HTTP",
                notification_body=f"O site {cfg.url} respondeu HTTP {response.status_code}.",
            )
        response.raise_for_status()
        body = response.text

        if cfg.check_mode in ("keyword_present", "keyword_absent"):
            kw = (cfg.keyword or "").strip()
            if not kw:
                return CheckResult(
                    status=CheckStatus.ERROR,
                    summary="Palavra-chave obrigatoria para o modo selecionado.",
                    error_message="keyword vazia",
                )
            found = kw.lower() in body.lower()
            matched = found if cfg.check_mode == "keyword_present" else not found
            if matched and not prev.last_matched:
                return CheckResult(
                    status=CheckStatus.MATCH_FOUND,
                    summary=f"Condicao atingida ({cfg.check_mode}) para '{kw}'.",
                    new_state=HttpMonitorState(last_matched=True).model_dump(mode="json"),
                    notification_title=f"Alerta encontrado: {kw}",
                    notification_body=f"A condicao '{cfg.check_mode}' foi atingida em {cfg.url}.",
                    payload={"matched": True, "keyword": kw},
                )
            return CheckResult(
                status=CheckStatus.NO_CHANGE,
                summary=f"Sem alteracao (matched={matched}).",
                new_state=HttpMonitorState(last_matched=matched).model_dump(mode="json"),
                payload={"matched": matched},
            )

        if cfg.target_max_value is None:
            return CheckResult(
                status=CheckStatus.ERROR,
                summary="target_max_value e obrigatorio no modo price_below.",
                error_message="target_max_value ausente",
            )

        matches = re.findall(cfg.price_regex, body)
        if not matches:
            return CheckResult(
                status=CheckStatus.NO_CHANGE,
                summary="Nenhum valor numerico correspondente ao regex foi encontrado.",
                new_state=prev.model_dump(mode="json"),
            )

        parsed_values = [_parse_number(m if isinstance(m, str) else m[0]) for m in matches]
        lowest = min(parsed_values)
        improved = prev.last_best_value is None or lowest < prev.last_best_value

        if lowest <= cfg.target_max_value and improved:
            return CheckResult(
                status=CheckStatus.MATCH_FOUND,
                summary=f"Valor encontrado ({lowest:.2f}) <= alvo ({cfg.target_max_value:.2f}).",
                new_state=HttpMonitorState(last_matched=True, last_best_value=lowest).model_dump(mode="json"),
                notification_title=f"Valor caiu para {lowest:.2f}",
                notification_body=f"Encontrado {lowest:.2f} (alvo: {cfg.target_max_value:.2f}) em {cfg.url}.",
                payload={"lowest_value": lowest, "target": cfg.target_max_value},
            )

        return CheckResult(
            status=CheckStatus.NO_CHANGE,
            summary=f"Menor valor atual: {lowest:.2f} (alvo: {cfg.target_max_value:.2f}).",
            new_state=HttpMonitorState(
                last_matched=lowest <= cfg.target_max_value,
                last_best_value=prev.last_best_value if lowest > cfg.target_max_value else lowest,
            ).model_dump(mode="json"),
            payload={"lowest_value": lowest},
        )
