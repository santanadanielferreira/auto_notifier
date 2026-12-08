from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, List, Optional

from pydantic import BaseModel, Field

from app.modules.base import (
    BaseCheckModule,
    CheckContext,
    CheckResult,
    CheckStatus,
    ExecutionMode,
    ModuleManifest,
)

ISO_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
BR_DATE_RE = re.compile(r"\b(\d{2}/\d{2}/20\d{2})\b")


class AppointmentMonitorConfig(BaseModel):
    url: str = Field(
        title="URL de Consulta de Datas",
        description="Endpoint ou pagina com as datas disponiveis para agendamento",
        min_length=8,
    )
    current_appointment_date: date = Field(
        title="Sua Data Atual (YYYY-MM-DD)",
        description="O alerta so dispara se surgir vaga anterior a esta data",
    )
    location_label: str = Field(
        default="Posto / Consulado",
        title="Local / Unidade",
        description="Nome amigavel do posto ou unidade exibido na notificacao",
    )
    json_dates_key: Optional[str] = Field(
        default=None,
        title="Chave JSON das Datas (opcional)",
        description="Se a resposta for JSON, nome do campo contendo a lista ou texto de datas",
    )


class AppointmentMonitorState(BaseModel):
    last_best_date: Optional[str] = None


def _extract_dates(payload_text: str) -> List[date]:
    found: List[date] = []
    for match in ISO_DATE_RE.findall(payload_text):
        try:
            found.append(date.fromisoformat(match))
        except ValueError:
            pass
    for match in BR_DATE_RE.findall(payload_text):
        try:
            found.append(datetime.strptime(match, "%d/%m/%Y").date())
        except ValueError:
            pass
    return sorted(set(found))


class AppointmentMonitorModule(BaseCheckModule):
    """Modulo para monitorar datas mais proximas de agendamento (passaporte, consulado, etc)."""

    manifest = ModuleManifest(
        slug="appointment_monitor",
        name="Monitor de Agendamento (Passaporte / Consulado)",
        description="Compara datas disponiveis contra sua data atual e alerta somente quando surgir vaga mais proxima.",
        category="agendamentos",
        accent_color="#4338ca",
        execution_mode=ExecutionMode.HTTP,
        default_interval_minutes=120,
        requires_auth_session=True,
    )
    config_model = AppointmentMonitorConfig
    state_model = AppointmentMonitorState

    async def check(
        self,
        config: BaseModel,
        last_state: BaseModel,
        context: CheckContext,
    ) -> CheckResult:
        cfg = AppointmentMonitorConfig.model_validate(config)
        prev = AppointmentMonitorState.model_validate(last_state)

        cookies = context.session_data.get("cookies") if isinstance(context.session_data, dict) else None
        headers = context.session_data.get("headers") if isinstance(context.session_data, dict) else None
        response = await context.httpx_client.get(cfg.url, cookies=cookies, headers=headers)

        lowered_url = str(response.url).lower()
        if response.status_code in (401, 403) or "login" in lowered_url or "captcha" in response.text.lower():
            return CheckResult(
                status=CheckStatus.ACTION_REQUIRED,
                summary=f"Sessao expirada ou verificacao manual exigida em {cfg.location_label}.",
                new_state=prev.model_dump(mode="json"),
                notification_title=f"Renovar sessao: {cfg.location_label}",
                notification_body="O portal solicitou login ou verificacao humana. Atualize a sessao no painel.",
            )

        response.raise_for_status()
        text_to_scan = response.text

        if cfg.json_dates_key:
            try:
                data: Any = response.json()
                if isinstance(data, dict) and cfg.json_dates_key in data:
                    text_to_scan = str(data[cfg.json_dates_key])
            except ValueError:
                pass

        dates = _extract_dates(text_to_scan)
        if not dates:
            return CheckResult(
                status=CheckStatus.NO_CHANGE,
                summary=f"Nenhuma data disponivel identificada em {cfg.location_label}.",
                new_state=prev.model_dump(mode="json"),
            )

        earliest = dates[0]
        earliest_iso = earliest.isoformat()
        prev_best = date.fromisoformat(prev.last_best_date) if prev.last_best_date else None

        is_earlier_than_target = earliest < cfg.current_appointment_date
        is_better_than_last = prev_best is None or earliest < prev_best

        if is_earlier_than_target and is_better_than_last:
            return CheckResult(
                status=CheckStatus.MATCH_FOUND,
                summary=f"Vaga mais proxima encontrada em {cfg.location_label}: {earliest_iso} (atual: {cfg.current_appointment_date.isoformat()}).",
                new_state=AppointmentMonitorState(last_best_date=earliest_iso).model_dump(mode="json"),
                notification_title=f"Nova vaga antecipada: {earliest_iso}",
                notification_body=(
                    f"Local: {cfg.location_label}\n"
                    f"Data disponivel: {earliest_iso}\n"
                    f"Sua data atual: {cfg.current_appointment_date.isoformat()}\n\n"
                    f"Agendar agora:\n{cfg.url}"
                ),
                payload={"earliest_date": earliest_iso, "all_dates": [d.isoformat() for d in dates[:10]]},
            )

        return CheckResult(
            status=CheckStatus.NO_CHANGE,
            summary=f"Menor data disponivel ({earliest_iso}) nao melhora a data atual ({cfg.current_appointment_date.isoformat()}).",
            new_state=AppointmentMonitorState(last_best_date=earliest_iso).model_dump(mode="json"),
            payload={"earliest_date": earliest_iso},
        )
