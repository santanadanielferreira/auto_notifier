from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, Optional

from fastapi import WebSocket, WebSocketDisconnect

from app.core.auth import decode_token
from app.core.config import Settings
from app.core.crypto import decrypt_dict, encrypt_dict
from app.db.models import Watcher
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)


def _authorize_live_token(token: str, watcher_id: int, secret_key: str) -> bool:
    try:
        payload = decode_token(token, secret_key)
    except Exception:
        return False

    purpose = payload.get("purpose")
    if purpose == "admin":
        return True
    if purpose == "session_renew" and payload.get("watcher_id") == watcher_id:
        return True
    return False


async def handle_live_session_ws(
    websocket: WebSocket,
    watcher_id: int,
    token: str,
    width: int,
    height: int,
    settings: Settings,
    browser_semaphore: asyncio.Semaphore,
) -> None:
    """Transmite sessao Chromium ao vivo via CDP Screencast para login/renovar storage_state."""
    if not token or not _authorize_live_token(token, watcher_id, settings.SECRET_KEY):
        await websocket.close(code=4401, reason="Token invalido ou expirado.")
        return

    db = SessionLocal()
    try:
        watcher = db.get(Watcher, watcher_id)
        if watcher is None:
            await websocket.close(code=4404, reason="Watcher nao encontrado.")
            return
        start_url = str(
            (watcher.config_json or {}).get("booking_url")
            or (watcher.config_json or {}).get("url")
            or "https://servicos.pf.gov.br"
        )
        saved_state = decrypt_dict(watcher.session_data_encrypted, settings.SECRET_KEY)
    finally:
        db.close()

    await websocket.accept()

    try:
        await asyncio.wait_for(browser_semaphore.acquire(), timeout=10.0)
    except asyncio.TimeoutError:
        await websocket.send_json(
            {"type": "error", "message": "Outro navegador esta em uso no momento. Tente em instantes."}
        )
        await websocket.close(code=1013)
        return

    try:
        from playwright.async_api import async_playwright
    except ImportError:
        browser_semaphore.release()
        await websocket.send_json(
            {"type": "error", "message": "Playwright nao esta instalado neste servidor."}
        )
        await websocket.close(code=1011)
        return

    vp_w = min(max(width, 360), 1280)
    vp_h = min(max(height, 640), 900)

    pw = None
    browser = None
    context = None
    cdp = None
    try:
        pw = await async_playwright().start()
        browser = await pw.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        ctx_kwargs: Dict[str, Any] = {"viewport": {"width": vp_w, "height": vp_h}}
        if isinstance(saved_state, dict) and ("cookies" in saved_state or "origins" in saved_state):
            ctx_kwargs["storage_state"] = saved_state

        context = await browser.new_context(**ctx_kwargs)
        page = await context.new_page()
        cdp = await context.new_cdp_session(page)

        async def _on_frame(event: Dict[str, Any]) -> None:
            session_id = event.get("sessionId")
            data = event.get("data")
            if session_id is not None and cdp is not None:
                try:
                    await cdp.send("Page.screencastFrameAck", {"sessionId": session_id})
                except Exception:
                    pass
            if data:
                try:
                    await websocket.send_json(
                        {"type": "frame", "data": data, "url": page.url}
                    )
                except Exception:
                    pass

        cdp.on("Page.screencastFrame", lambda ev: asyncio.create_task(_on_frame(ev)))
        await cdp.send(
            "Page.startScreencast",
            {
                "format": "jpeg",
                "quality": 65,
                "maxWidth": vp_w,
                "maxHeight": vp_h,
                "everyNthFrame": 2,
            },
        )

        await websocket.send_json({"type": "status", "message": f"Abrindo {start_url}..."})
        try:
            await page.goto(start_url, wait_until="domcontentloaded", timeout=30000)
        except Exception as nav_exc:
            await websocket.send_json({"type": "status", "message": f"Aviso ao navegar: {nav_exc}"})

        while True:
            raw_msg = await asyncio.wait_for(websocket.receive_text(), timeout=300.0)
            cmd = json.loads(raw_msg)
            action = cmd.get("type")

            if action == "click":
                x = float(cmd.get("x", 0))
                y = float(cmd.get("y", 0))
                await page.mouse.click(x, y)
            elif action == "type":
                text = str(cmd.get("text", ""))
                if text:
                    await page.keyboard.type(text, delay=25)
            elif action == "key":
                key_name = str(cmd.get("key", ""))
                if key_name:
                    await page.keyboard.press(key_name)
            elif action == "scroll":
                delta_y = float(cmd.get("deltaY", 300))
                await page.mouse.wheel(0, delta_y)
            elif action == "navigate":
                target_url = str(cmd.get("url", "")).strip()
                if target_url.startswith(("http://", "https://")):
                    await page.goto(target_url, wait_until="domcontentloaded", timeout=30000)
            elif action == "save_session":
                storage_state = await context.storage_state()
                db_save = SessionLocal()
                try:
                    w_obj = db_save.get(Watcher, watcher_id)
                    if w_obj is not None:
                        w_obj.session_data_encrypted = encrypt_dict(storage_state, settings.SECRET_KEY)
                        if w_obj.status == "ACTION_REQUIRED":
                            w_obj.status = "IDLE"
                        db_save.commit()
                finally:
                    db_save.close()
                await websocket.send_json({"type": "saved", "message": "Sessao salva com sucesso."})
                break
    except asyncio.TimeoutError:
        try:
            await websocket.send_json({"type": "error", "message": "Sessao encerrada por inatividade (5 min)."})
        except Exception:
            pass
    except WebSocketDisconnect:
        logger.info("Cliente desconectou da sessao ao vivo do watcher %s", watcher_id)
    except Exception as exc:
        logger.exception("Erro na sessao ao vivo do watcher %s", watcher_id)
        try:
            await websocket.send_json({"type": "error", "message": str(exc)})
        except Exception:
            pass
    finally:
        for res in (context, browser):
            if res is not None:
                try:
                    await res.close()
                except Exception:
                    pass
        if pw is not None:
            try:
                await pw.stop()
            except Exception:
                pass
        browser_semaphore.release()
        try:
            await websocket.close()
        except Exception:
            pass
