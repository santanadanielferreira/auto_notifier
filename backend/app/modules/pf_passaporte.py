from __future__ import annotations

import re
from datetime import date, datetime
from typing import List, Optional, Tuple

from pydantic import BaseModel, Field

from app.modules.base import (
    BaseCheckModule,
    CheckContext,
    CheckResult,
    CheckStatus,
    ExecutionMode,
    ModuleManifest,
)

BR_DATE_RE = re.compile(r"\b(\d{2}/\d{2}/20\d{2})\b")
ISO_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")

AUTH_OR_CAPTCHA_MARKERS = (
    "sso.acesso.gov.br",
    "g-recaptcha",
    "recaptcha",
    "hcaptcha",
    "cf-turnstile",
    "turnstile",
    "entrar com gov.br",
    "sessao expirada",
    "sessão expirada",
)


class PfPassaporteConfig(BaseModel):
    booking_url: str = Field(
        default="https://servicos.pf.gov.br/sinpa/paginaInicialAgendamento.do",
        title="URL de Agendamento (SINPA)",
        description="Link direto do portal de agendamento/reagendamento enviado no alerta",
        min_length=8,
    )
    protocol_number: str = Field(
        title="Numero do Protocolo (GRU paga)",
        description="Protocolo da solicitacao de passaporte ja preenchida e compensada",
        min_length=4,
    )
    cpf: str = Field(
        title="CPF do Titular",
        description="CPF utilizado na consulta/reagendamento do SINPA (somente digitos)",
        min_length=11,
        json_schema_extra={"format": "password"},
    )
    birth_date: str = Field(
        title="Data de Nascimento (DD/MM/AAAA)",
        description="Data de nascimento do titular conforme cadastro da PF",
        min_length=8,
    )
    uf: str = Field(
        default="SP",
        title="UF",
        description="Sigla do estado desejado (ex: SP, RJ, MG)",
        min_length=2,
        max_length=2,
    )
    preferred_posts: Optional[str] = Field(
        default=None,
        title="Postos Preferidos (opcional)",
        description="Nomes separados por virgula (ex: Lapa, Eldorado, Guarulhos)",
    )
    current_appointment_date: date = Field(
        title="Sua Data Atual Agendada",
        description="Alerta somente quando surgir vaga estritamente anterior a esta data",
    )
    date_css_selector: Optional[str] = Field(
        default=None,
        title="Seletor CSS de Datas (opcional)",
        description="Se informado, foca a extracao de datas nos elementos correspondentes",
    )


class PfPassaporteState(BaseModel):
    last_best_date: Optional[str] = None
    last_best_post: Optional[str] = None


def detect_auth_or_captcha(current_url: str, html: str) -> bool:
    """Identifica redirecionamento para login gov.br ou desafio CAPTCHA sem burlar."""
    haystack = f"{current_url}\n{html}".lower()
    return any(marker in haystack for marker in AUTH_OR_CAPTCHA_MARKERS)


def extract_dates_from_text(text: str) -> List[date]:
    """Extrai datas unicas ordenadas da mais proxima para a mais distante."""
    found: List[date] = []
    for raw in BR_DATE_RE.findall(text):
        try:
            found.append(datetime.strptime(raw, "%d/%m/%Y").date())
        except ValueError:
            pass
    for raw in ISO_DATE_RE.findall(text):
        try:
            found.append(date.fromisoformat(raw))
        except ValueError:
            pass
    return sorted(set(found))


def evaluate_dates(
    candidates: List[Tuple[date, str]],
    config: PfPassaporteConfig,
    prev_state: PfPassaporteState,
) -> CheckResult:
    """Compara datas candidatas contra current_appointment_date e last_best_date."""
    if not candidates:
        return CheckResult(
            status=CheckStatus.NO_CHANGE,
            summary="Nenhuma data disponivel identificada no portal SINPA.",
            new_state=prev_state.model_dump(mode="json"),
        )

    filtered = candidates
    if config.preferred_posts:
        wanted = [p.strip().lower() for p in config.preferred_posts.split(",") if p.strip()]
        matched_wanted = [
            (dt, post)
            for dt, post in candidates
            if any(w in post.lower() for w in wanted)
        ]
        if matched_wanted:
            filtered = matched_wanted

    filtered.sort(key=lambda item: item[0])
    earliest_dt, earliest_post = filtered[0]
    earliest_iso = earliest_dt.isoformat()
    post_label = earliest_post or f"UF {config.uf.upper()}"

    prev_best = date.fromisoformat(prev_state.last_best_date) if prev_state.last_best_date else None
    is_earlier_than_target = earliest_dt < config.current_appointment_date
    is_better_than_last = prev_best is None or earliest_dt < prev_best

    days_saved = (config.current_appointment_date - earliest_dt).days
    br_earliest = earliest_dt.strftime("%d/%m/%Y")
    br_target = config.current_appointment_date.strftime("%d/%m/%Y")

    if is_earlier_than_target and is_better_than_last:
        return CheckResult(
            status=CheckStatus.MATCH_FOUND,
            summary=(
                f"Nova vaga de passaporte mais proxima: {br_earliest} em {post_label} "
                f"(antecipa {days_saved} dias em relacao a {br_target})."
            ),
            new_state=PfPassaporteState(
                last_best_date=earliest_iso,
                last_best_post=post_label,
            ).model_dump(mode="json"),
            notification_title=f"Passaporte: vaga antecipada para {br_earliest}",
            notification_body=(
                f"Posto: {post_label}\n"
                f"Nova data disponivel: {br_earliest}\n"
                f"Data de referencia: {br_target} ({days_saved} dias mais cedo)\n\n"
                f"Agendar agora:\n{config.booking_url}"
            ),
            payload={
                "earliest_date": earliest_iso,
                "matched_post": post_label,
                "days_saved": days_saved,
                "booking_url": config.booking_url,
            },
        )

    return CheckResult(
        status=CheckStatus.NO_CHANGE,
        summary=(
            f"Menor data vista ({br_earliest} em {post_label}) nao antecipa "
            f"a melhor ja registrada ({prev_state.last_best_date or br_target})."
        ),
        new_state=PfPassaporteState(
            last_best_date=prev_state.last_best_date or earliest_iso,
            last_best_post=prev_state.last_best_post or post_label,
        ).model_dump(mode="json"),
        payload={
            "earliest_date": earliest_iso,
            "matched_post": post_label,
            "booking_url": config.booking_url,
        },
    )


class PfPassaporteModule(BaseCheckModule):
    """Modulo especializado para agendamento de passaporte no SINPA / Policia Federal."""

    manifest = ModuleManifest(
        slug="pf_passaporte",
        name="Passaporte PF (SINPA)",
        description="Consulta vagas de agendamento de passaporte na Policia Federal usando sessao autenticada e notifica quando surge data mais proxima.",
        category="agendamentos",
        accent_color="#1d4ed8",
        execution_mode=ExecutionMode.BROWSER,
        default_interval_minutes=60,
        requires_auth_session=True,
    )
    config_model = PfPassaporteConfig
    state_model = PfPassaporteState

    async def check(
        self,
        config: BaseModel,
        last_state: BaseModel,
        context: CheckContext,
    ) -> CheckResult:
        cfg = PfPassaporteConfig.model_validate(config)
        prev = PfPassaporteState.model_validate(last_state)

        from playwright.async_api import async_playwright

        pw = await async_playwright().start()
        browser = None
        context_pw = None
        try:
            browser = await pw.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            ctx_kwargs = {"viewport": {"width": 1280, "height": 800}}
            if isinstance(context.session_data, dict) and (
                "cookies" in context.session_data or "origins" in context.session_data
            ):
                ctx_kwargs["storage_state"] = context.session_data

            context_pw = await browser.new_context(**ctx_kwargs)
            page = await context_pw.new_page()
            await page.goto(cfg.booking_url, wait_until="domcontentloaded", timeout=30000)

            html = await page.content()
            if detect_auth_or_captcha(page.url, html):
                return CheckResult(
                    status=CheckStatus.ACTION_REQUIRED,
                    summary="Portal PF/gov.br exigiu login ou verificacao humana (CAPTCHA).",
                    new_state=prev.model_dump(mode="json"),
                    notification_title="Acao necessaria: renovar sessao Passaporte PF",
                    notification_body=(
                        "A sessao do SINPA/gov.br expirou ou solicitou verificacao humana. "
                        "Use o link abaixo para logar novamente pelo painel."
                    ),
                )

            await self._try_fill_sinpa_form(page, cfg)
            await page.wait_for_timeout(1500)
            html_after = await page.content()
            if detect_auth_or_captcha(page.url, html_after):
                return CheckResult(
                    status=CheckStatus.ACTION_REQUIRED,
                    summary="Portal PF/gov.br solicitou verificacao humana apos consulta.",
                    new_state=prev.model_dump(mode="json"),
                    notification_title="Acao necessaria: renovar sessao Passaporte PF",
                    notification_body="O portal solicitou login ou CAPTCHA ao consultar datas.",
                )

            candidates = await self._scrape_candidates(page, cfg)
            return evaluate_dates(candidates, cfg, prev)
        finally:
            for res in (context_pw, browser):
                if res is not None:
                    try:
                        await res.close()
                    except Exception:
                        pass
            await pw.stop()

    async def _try_fill_sinpa_form(self, page, cfg: PfPassaporteConfig) -> None:
        field_attempts = [
            ("input[name*='protocolo' i], input[id*='protocolo' i]", cfg.protocol_number),
            ("input[name*='cpf' i], input[id*='cpf' i]", cfg.cpf),
            ("input[name*='nascimento' i], input[id*='nascimento' i]", cfg.birth_date),
        ]
        filled_any = False
        for selector, value in field_attempts:
            loc = page.locator(selector).first
            if await loc.count() > 0:
                await loc.fill(value)
                filled_any = True

        uf_loc = page.locator("select[name*='uf' i], select[id*='uf' i]").first
        if await uf_loc.count() > 0:
            try:
                await uf_loc.select_option(cfg.uf.upper())
            except Exception:
                pass

        if filled_any:
            submit_loc = page.locator("button[type='submit'], input[type='submit']").first
            if await submit_loc.count() > 0:
                await submit_loc.click()

    async def _scrape_candidates(self, page, cfg: PfPassaporteConfig) -> List[Tuple[date, str]]:
        candidates: List[Tuple[date, str]] = []
        if cfg.date_css_selector:
            elements = page.locator(cfg.date_css_selector)
            count = await elements.count()
            for idx in range(min(count, 50)):
                txt = await elements.nth(idx).inner_text()
                for dt in extract_dates_from_text(txt):
                    candidates.append((dt, txt.strip()[:80]))

        if not candidates:
            body_text = await page.locator("body").inner_text()
            for line in body_text.splitlines():
                dates_in_line = extract_dates_from_text(line)
                for dt in dates_in_line:
                    candidates.append((dt, line.strip()[:80]))

        return candidates
