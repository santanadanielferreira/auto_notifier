from __future__ import annotations

import json
from pathlib import Path
from typing import List

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.core.crypto import decrypt_dict, encrypt_dict
from app.db.base import Base
from app.db.models import NotificationChannel, Watcher
from app.main import create_app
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
    assert {"http_monitor", "appointment_monitor"}.issubset(slugs)
    for mod in mod_list:
        assert "properties" in mod["config_schema"]

    notifiers = NotifierRegistry()
    notifiers.discover()
    notif_list = notifiers.list_notifiers()
    types = {n["channel_type"] for n in notif_list}
    assert {"whatsapp", "webhook"}.issubset(types)


def test_crypto_roundtrip_and_channel_secret_masking(isolated_env, monkeypatch) -> None:
    settings, engine, SessionTesting = isolated_env
    monkeypatch.setattr("app.api.routes.get_settings", lambda: settings)
    monkeypatch.setattr("app.db.session.engine", engine)

    secret_payload = {"driver": "whatsmeow", "recipient_phone": "5511999999999", "basic_auth_password": "my-secret-password"}
    token = encrypt_dict(secret_payload, settings.SECRET_KEY)
    assert "my-secret-password" not in token
    assert decrypt_dict(token, settings.SECRET_KEY) == secret_payload

    app = create_app(settings=settings, auto_create_tables=False)
    from app.db.session import get_db

    def override_get_db():
        db = SessionTesting()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[type(settings)] = lambda: settings

    from app.core.config import get_settings as orig_get_settings
    app.dependency_overrides[orig_get_settings] = lambda: settings

    with TestClient(app) as client:
        resp_modules = client.get("/api/modules")
        assert resp_modules.status_code == 200
        assert len(resp_modules.json()) >= 2

        resp_ch = client.post(
            "/api/channels",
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
        assert resp_ch.status_code == 201, resp_ch.text
        ch_data = resp_ch.json()
        assert ch_data["config"]["basic_auth_password"] == "********"

        resp_bad = client.post(
            "/api/watchers",
            json={
                "name": "Invalido",
                "module_slug": "appointment_monitor",
                "config_json": {"url": "short"},
                "schedule_type": "interval",
                "schedule_value": "30",
            },
        )
        assert resp_bad.status_code == 422

        resp_w = client.post(
            "/api/watchers",
            json={
                "name": "Passaporte PF",
                "module_slug": "appointment_monitor",
                "config_json": {
                    "url": "https://portal.exemplo.gov.br/datas",
                    "current_appointment_date": "2027-02-20",
                    "location_label": "Posto Lapa SP",
                },
                "schedule_type": "interval",
                "schedule_value": "60",
                "channel_ids": [ch_data["id"]],
            },
        )
        assert resp_w.status_code == 201, resp_w.text
        w_data = resp_w.json()
        assert w_data["channel_ids"] == [ch_data["id"]]


@pytest.mark.asyncio
async def test_whatsapp_notifier_both_drivers() -> None:
    captured_requests: List[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return httpx.Response(200, json={"ok": True})

    notifier = WhatsAppNotifier()
    msg = NotificationMessage(title="Vaga Encontrada", body="Data 2026-12-20 disponivel")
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
    assert str(captured_requests[0].url) == "http://whatsapp.local:3000/send/message"
    body0 = json.loads(captured_requests[0].content.decode("utf-8"))
    assert body0["phone"] == "5511999999999"

    assert str(captured_requests[1].url) == "https://graph.facebook.com/v21.0/123456789/messages"
    assert captured_requests[1].headers["authorization"] == "Bearer meta-token-abc"


@pytest.mark.asyncio
async def test_runner_deduplication_and_action_required_without_spam(isolated_env) -> None:
    settings, _, SessionTesting = isolated_env
    modules = ModuleRegistry()
    modules.discover()
    notifiers = NotifierRegistry()
    notifiers.discover()

    db = SessionTesting()
    channel = NotificationChannel(
        name="WhatsApp Teste",
        channel_type="whatsapp",
        config_encrypted=encrypt_dict(
            {
                "driver": "whatsmeow",
                "recipient_phone": "5511999999999",
                "base_url": "http://whatsapp.local:3000",
            },
            settings.SECRET_KEY,
        ),
        is_active=True,
    )
    db.add(channel)
    db.flush()

    watcher = Watcher(
        name="Passaporte Teste",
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

    # Run 0: finds 2027-01-15 (< 2027-03-01) -> MATCH_FOUND & notifies
    run0 = await runner.run_watcher(watcher_id)
    assert run0.status == "MATCH_FOUND"
    assert run0.notified is True
    assert len(sent_whatsapp_calls) == 1

    # Run 1: same date 2027-01-15 -> NO_CHANGE & no duplicate WhatsApp spam
    scenario["step"] = 1
    run1 = await runner.run_watcher(watcher_id)
    assert run1.status == "NO_CHANGE"
    assert run1.notified is False
    assert len(sent_whatsapp_calls) == 1

    # Run 2: even earlier date 2027-01-05 -> MATCH_FOUND & notifies again
    scenario["step"] = 2
    run2 = await runner.run_watcher(watcher_id)
    assert run2.status == "MATCH_FOUND"
    assert run2.notified is True
    assert len(sent_whatsapp_calls) == 2

    # Run 3: 403 -> ACTION_REQUIRED & notifies once
    scenario["step"] = 3
    run3 = await runner.run_watcher(watcher_id)
    assert run3.status == "ACTION_REQUIRED"
    assert run3.notified is True
    assert len(sent_whatsapp_calls) == 3

    # Run 4: still 403 -> ACTION_REQUIRED without repeating notification spam
    scenario["step"] = 4
    run4 = await runner.run_watcher(watcher_id)
    assert run4.status == "ACTION_REQUIRED"
    assert run4.notified is False
    assert len(sent_whatsapp_calls) == 3
