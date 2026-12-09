from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import List

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.schemas import PublicWatcherInfo
from app.core.auth import decode_token
from app.core.config import Settings
from app.core.crypto import decrypt_dict, encrypt_dict
from app.db.base import Base
from app.db.models import NotificationChannel, Subscriber, Watcher, WatcherSubscription
from app.main import create_app
from app.modules.base import CheckStatus
from app.modules.metro_sp import MetroLineConfig, MetroLineState, evaluate_line_status
from app.modules.pf_passaporte import (
    PfPassaporteConfig,
    PfPassaporteState,
    detect_auth_or_captcha,
    evaluate_dates,
)
from app.modules.registry import ModuleRegistry
from app.notifiers.base import NotificationMessage
from app.notifiers.registry import NotifierRegistry
from app.notifiers.whatsapp import WhatsAppConfig, WhatsAppNotifier
from app.services.runner import CheckRunner


@pytest.fixture()
def isolated_env(tmp_path: Path):
    db_file = tmp_path / "test_auto_notifier.db"
    settings = Settings(
        DATABASE_URL=f"sqlite:///{db_file.as_posix()}",
        SECRET_KEY="test-secret-key-for-fernet-encryption",
        ADMIN_USERNAME="admin",
        ADMIN_PASSWORD="strong-test-password",
        PUBLIC_BASE_URL="http://15.229.23.117",
        BATCH_NOTIFICATION_DELAY_SECONDS=0.0,
        SCHEDULER_ENABLED=False,
        RUN_HISTORY_RETENTION=5,
    )
    engine = create_engine(
        settings.DATABASE_URL,
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    SessionTesting = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return settings, engine, SessionTesting


def test_module_and_notifier_discovery_with_json_schema() -> None:
    modules = ModuleRegistry()
    modules.discover()
    mod_list = modules.list_modules()
    slugs = {m["slug"] for m in mod_list}
    assert {
        "http_monitor",
        "appointment_monitor",
        "pf_passaporte",
        "metro_linha_1_azul",
        "metro_linha_5_lilas",
        "metro_linha_9_esmeralda",
    }.issubset(slugs)
    colors_by_slug = {m["slug"]: m["accent_color"] for m in mod_list}
    assert colors_by_slug["metro_linha_1_azul"] == "#005ba8"
    assert colors_by_slug["metro_linha_5_lilas"] == "#9b3fa8"
    assert colors_by_slug["metro_linha_9_esmeralda"] == "#39aa91"
    for mod in mod_list:
        assert "properties" in mod["config_schema"]

    notifiers = NotifierRegistry()
    notifiers.discover()
    notif_list = notifiers.list_notifiers()
    types = {n["channel_type"] for n in notif_list}
    assert {"whatsapp", "webhook"}.issubset(types)


def test_metro_sp_line_evaluation_transitions() -> None:
    cfg = MetroLineConfig(ignore_closed_hours=True, notify_on_recovery=True)
    line_normal = {
        "linha": 1,
        "rotulo": "Linha 1-Azul",
        "cor": "#005ba8",
        "status": "Operação Normal",
        "descricao": "",
        "operadora": "Metrô de São Paulo",
    }
    res0 = evaluate_line_status(line_normal, cfg, MetroLineState())
    assert res0.status == CheckStatus.NO_CHANGE

    line_slow = {
        **line_normal,
        "status": "Velocidade Reduzida",
        "descricao": "Falha em equipamento de via na estacao Se.",
    }
    st0 = MetroLineState.model_validate(res0.new_state)
    res1 = evaluate_line_status(line_slow, cfg, st0)
    assert res1.status == CheckStatus.MATCH_FOUND
    assert "Velocidade Reduzida" in res1.summary
    assert "Trilhos Agora" in (res1.notification_body or "")

    # Repeated same incident -> NO_CHANGE
    st1 = MetroLineState.model_validate(res1.new_state)
    res2 = evaluate_line_status(line_slow, cfg, st1)
    assert res2.status == CheckStatus.NO_CHANGE

    # Closed hours -> ignored
    line_closed = {**line_normal, "status": "Operação Encerrada", "descricao": ""}
    res3 = evaluate_line_status(line_closed, cfg, st1)
    assert res3.status == CheckStatus.NO_CHANGE

    # Recovery -> MATCH_FOUND
    st3 = MetroLineState.model_validate(res3.new_state)
    res4 = evaluate_line_status(line_normal, cfg, st3)
    assert res4.status == CheckStatus.MATCH_FOUND
    assert res4.payload.get("recovered") is True


def test_pf_passaporte_date_evaluation_and_captcha_detection() -> None:
    assert detect_auth_or_captcha("https://sso.acesso.gov.br/login", "<html></html>") is True
    assert detect_auth_or_captcha("https://servicos.pf.gov.br", '<div class="g-recaptcha"></div>') is True
    assert detect_auth_or_captcha("https://servicos.pf.gov.br/sinpa", "<div>Vagas disponiveis</div>") is False

    cfg = PfPassaporteConfig(
        booking_url="https://servicos.pf.gov.br/sinpa/agendar",
        protocol_number="1234567890",
        cpf="12345678901",
        birth_date="01/01/1990",
        uf="SP",
        preferred_posts="Lapa, Eldorado",
        current_appointment_date=date(2027, 3, 20),
    )

    # First check: finds earlier date at preferred post
    res1 = evaluate_dates(
        [(date(2027, 2, 10), "Posto Lapa SP"), (date(2027, 1, 15), "Posto Campinas")],
        cfg,
        PfPassaporteState(),
    )
    assert res1.status == CheckStatus.MATCH_FOUND
    assert res1.payload["earliest_date"] == "2027-02-10"
    assert "https://servicos.pf.gov.br/sinpa/agendar" in (res1.notification_body or "")

    # Second check: same best date -> NO_CHANGE
    prev_state = PfPassaporteState.model_validate(res1.new_state)
    res2 = evaluate_dates([(date(2027, 2, 10), "Posto Lapa SP")], cfg, prev_state)
    assert res2.status == CheckStatus.NO_CHANGE

    # Third check: even earlier date -> MATCH_FOUND
    res3 = evaluate_dates([(date(2027, 1, 28), "Posto Eldorado")], cfg, prev_state)
    assert res3.status == CheckStatus.MATCH_FOUND
    assert res3.payload["earliest_date"] == "2027-01-28"


def test_auth_protection_secret_masking_and_public_signup(isolated_env, monkeypatch) -> None:
    settings, engine, SessionTesting = isolated_env
    monkeypatch.setattr("app.api.routes.get_settings", lambda: settings)
    monkeypatch.setattr("app.core.auth.get_settings", lambda: settings)
    monkeypatch.setattr("app.db.session.engine", engine)

    secret_payload = {
        "driver": "whatsmeow",
        "recipient_phone": "5511999999999",
        "basic_auth_password": "my-secret-password",
    }
    token = encrypt_dict(secret_payload, settings.SECRET_KEY)
    assert "my-secret-password" not in token
    assert decrypt_dict(token, settings.SECRET_KEY) == secret_payload

    app = create_app(settings=settings, auto_create_tables=False)
    from app.core.config import get_settings as orig_get_settings
    from app.db.session import get_db

    def override_get_db():
        db = SessionTesting()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[orig_get_settings] = lambda: settings

    with TestClient(app) as client:
        # Unauthenticated request must fail with 401
        assert client.get("/api/watchers").status_code == 401
        assert client.get("/api/health").status_code == 200

        # Login with wrong password fails
        bad_login = client.post(
            "/api/auth/login",
            json={"username": "admin", "password": "wrong"},
        )
        assert bad_login.status_code == 401

        # Login succeeds
        login_resp = client.post(
            "/api/auth/login",
            json={"username": "admin", "password": "strong-test-password"},
        )
        assert login_resp.status_code == 200
        jwt_token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {jwt_token}"}

        resp_ch = client.post(
            "/api/channels",
            headers=headers,
            json={
                "name": "Meu WhatsApp",
                "channel_type": "whatsapp",
                "config": {
                    "driver": "whatsmeow",
                    "recipient_phone": "5511988887777",
                    "base_url": "http://whatsapp:3000",
                    "basic_auth_user": "admin",
                    "basic_auth_password": "super-secret-value",
                },
                "is_active": True,
            },
        )
        assert resp_ch.status_code == 201
        ch_data = resp_ch.json()
        assert ch_data["config"]["basic_auth_password"] == "********"
        assert ch_data["created_at"].endswith("Z")

        resp_w = client.post(
            "/api/watchers",
            headers=headers,
            json={
                "name": "Passaporte PF",
                "module_slug": "pf_passaporte",
                "config_json": {
                    "booking_url": "https://servicos.pf.gov.br/sinpa/agendar",
                    "protocol_number": "2026999888",
                    "cpf": "12345678901",
                    "birth_date": "10/05/1992",
                    "uf": "SP",
                    "current_appointment_date": "2027-02-20",
                },
                "schedule_type": "interval",
                "schedule_value": "60",
                "allow_public_signup": True,
                "channel_ids": [ch_data["id"]],
            },
        )
        assert resp_w.status_code == 201, resp_w.text
        w_data = resp_w.json()
        assert w_data["config_json"]["cpf"] == "********"
        assert w_data["created_at"].endswith("Z")
        naive_info = PublicWatcherInfo(
            id=1,
            name="Teste",
            module_slug="http_monitor",
            module_name="HTTP",
            description="Desc",
            category="geral",
            status="OK",
            last_run_at=datetime(2026, 12, 9, 19, 57, 0),
            allow_public_signup=True,
        )
        assert naive_info.model_dump(mode="json")["last_run_at"].endswith("Z")

        # Public signup endpoint works when allow_public_signup=True
        pub_info = client.get(f"/api/public/watchers/{w_data['id']}")
        assert pub_info.status_code == 200
        pub_sub = client.post(
            f"/api/public/watchers/{w_data['id']}/subscribe",
            json={
                "name": "Maria Silva",
                "phone": "+55 (11) 97777-6666",
                "target_date": "2027-02-15",
            },
        )
        assert pub_sub.status_code == 201
        assert pub_sub.json()["subscriber_phone"] == "5511977776666"

        # Renew link generates a short /r/<code> URL and valid session_renew JWT
        renew_resp = client.get(f"/api/watchers/{w_data['id']}/renew-link", headers=headers)
        assert renew_resp.status_code == 200
        assert "/r/" in renew_resp.json()["url"]
        code = renew_resp.json()["url"].rsplit("/r/", 1)[-1]
        resolved = client.get(f"/api/public/renew-code/{code}")
        assert resolved.status_code == 200
        assert resolved.json()["watcher_id"] == w_data["id"]
        decoded = decode_token(
            renew_resp.json()["token"],
            settings.SECRET_KEY,
            expected_purpose="session_renew",
        )
        assert decoded["watcher_id"] == w_data["id"]

        # Seed 3 Metro SP watchers and check public marketplace endpoint
        seed_resp = client.post("/api/watchers/seed-metro", headers=headers)
        assert seed_resp.status_code == 200
        assert len(seed_resp.json()) == 3

        mkt_resp = client.get("/api/public/marketplace")
        assert mkt_resp.status_code == 200
        mkt_slugs = {item["module_slug"] for item in mkt_resp.json()}
        assert {
            "metro_linha_1_azul",
            "metro_linha_5_lilas",
            "metro_linha_9_esmeralda",
        }.issubset(mkt_slugs)


@pytest.mark.asyncio
async def test_whatsapp_notifier_both_drivers_and_recipient_override(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.notifiers.whatsapp.get_settings",
        lambda: Settings(WA_BASIC_AUTH="admin:env-pass"),
    )
    captured_requests: List[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return httpx.Response(200, json={"ok": True})

    notifier = WhatsAppNotifier()
    msg = NotificationMessage(
        title="Vaga Encontrada",
        body="Data 2026-12-20 disponivel",
        recipient_override="5511977771111",
    )
    transport = httpx.MockTransport(handler)

    async with httpx.AsyncClient(transport=transport) as client:
        await notifier.send(
            WhatsAppConfig(
                driver="whatsmeow",
                recipient_phone="5511999999999",
                base_url="http://whatsapp.local:3000",
            ),
            msg,
            client,
        )
        await notifier.send(
            WhatsAppConfig(
                driver="meta_cloud",
                recipient_phone="5511999999999",
                meta_phone_number_id="123456789",
                meta_access_token="meta-token-abc",
            ),
            msg,
            client,
        )

    assert len(captured_requests) == 2
    assert captured_requests[0].headers["x-device-id"] == "default"
    assert "authorization" in captured_requests[0].headers
    body0 = json.loads(captured_requests[0].content.decode("utf-8"))
    assert body0["phone"] == "5511977771111"

    body1 = json.loads(captured_requests[1].content.decode("utf-8"))
    assert body1["to"] == "5511977771111"


@pytest.mark.asyncio
async def test_runner_batch_subscribers_and_admin_only_action_required(isolated_env) -> None:
    settings, _, SessionTesting = isolated_env
    modules = ModuleRegistry()
    modules.discover()
    notifiers = NotifierRegistry()
    notifiers.discover()

    db = SessionTesting()
    channel = NotificationChannel(
        name="WhatsApp Admin",
        channel_type="whatsapp",
        config_encrypted=encrypt_dict(
            {
                "driver": "whatsmeow",
                "recipient_phone": "5511900000000",
                "base_url": "http://whatsapp.local:3000",
            },
            settings.SECRET_KEY,
        ),
        is_active=True,
    )
    db.add(channel)
    db.flush()

    watcher = Watcher(
        name="Passaporte Lote",
        module_slug="appointment_monitor",
        config_json={
            "url": "https://portal.exemplo.gov.br/agenda",
            "current_appointment_date": "2027-03-01",
            "location_label": "Posto Central",
        },
        schedule_type="interval",
        schedule_value="60",
        is_active=True,
        channels=[channel],
    )
    db.add(watcher)
    db.flush()

    sub1 = Subscriber(name="Joao", phone="5511911111111", is_active=True)
    sub2 = Subscriber(name="Ana", phone="5511922222222", is_active=True)
    db.add_all([sub1, sub2])
    db.flush()

    # Joao wants before 2027-02-01; Ana wants before 2027-01-10
    db.add_all(
        [
            WatcherSubscription(
                watcher_id=watcher.id,
                subscriber_id=sub1.id,
                target_date=date(2027, 2, 1),
                is_active=True,
            ),
            WatcherSubscription(
                watcher_id=watcher.id,
                subscriber_id=sub2.id,
                target_date=date(2027, 1, 10),
                is_active=True,
            ),
        ]
    )
    db.commit()
    watcher_id = watcher.id
    db.close()

    scenario = {"step": 0}
    sent_whatsapp_calls: List[dict] = []

    def transport_handler(request: httpx.Request) -> httpx.Response:
        if "whatsapp.local" in str(request.url):
            sent_whatsapp_calls.append(json.loads(request.content.decode("utf-8")))
            return httpx.Response(200, json={"sent": True})

        step = scenario["step"]
        if step in (0, 1):
            return httpx.Response(200, json={"dates": ["2027-01-15", "2027-02-10"]})
        if step == 2:
            return httpx.Response(200, json={"dates": ["2027-01-05", "2027-01-15"]})
        return httpx.Response(403, text="Login necessario")

    transport = httpx.MockTransport(transport_handler)
    runner = CheckRunner(
        session_factory=SessionTesting,
        settings=settings,
        modules=modules,
        notifiers=notifiers,
        http_client_factory=lambda: httpx.AsyncClient(transport=transport, follow_redirects=True),
    )

    # Run 0: 2027-01-15 -> notifies Admin + Joao (Ana skipped because 01-15 >= 01-10)
    run0 = await runner.run_watcher(watcher_id)
    assert run0.status == "MATCH_FOUND"
    assert run0.payload_json["batch_notified_count"] == 1
    assert [c["phone"] for c in sent_whatsapp_calls] == ["5511900000000", "5511911111111"]

    # Run 1: same date -> NO_CHANGE, no duplicate notifications
    scenario["step"] = 1
    run1 = await runner.run_watcher(watcher_id)
    assert run1.status == "NO_CHANGE"
    assert len(sent_whatsapp_calls) == 2

    # Run 2: 2027-01-05 -> notifies Admin + Joao + Ana
    scenario["step"] = 2
    run2 = await runner.run_watcher(watcher_id)
    assert run2.status == "MATCH_FOUND"
    assert run2.payload_json["batch_notified_count"] == 2
    assert [c["phone"] for c in sent_whatsapp_calls[2:]] == [
        "5511900000000",
        "5511911111111",
        "5511922222222",
    ]

    # Run 3: 403 -> ACTION_REQUIRED sends short /r/<code> renewal link ONLY to Admin
    scenario["step"] = 3
    run3 = await runner.run_watcher(watcher_id)
    assert run3.status == "ACTION_REQUIRED"
    assert len(sent_whatsapp_calls) == 6
    assert sent_whatsapp_calls[-1]["phone"] == "5511900000000"
    assert "/r/" in sent_whatsapp_calls[-1]["message"]

    # Run 4: repeated 403 -> no spam
    scenario["step"] = 4
    run4 = await runner.run_watcher(watcher_id)
    assert run4.status == "ACTION_REQUIRED"
    assert run4.notified is False
    assert len(sent_whatsapp_calls) == 6
