from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Dict, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings

bearer_scheme = HTTPBearer(auto_error=False)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode((data + padding).encode("ascii"))


def create_access_token(
    subject: str,
    secret_key: str,
    expires_minutes: int,
    purpose: str = "admin",
    extra: Optional[Dict[str, Any]] = None,
) -> str:
    """Gera um token JWT HS256 assinado com a SECRET_KEY."""
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload: Dict[str, Any] = {
        "sub": subject,
        "purpose": purpose,
        "iat": now,
        "exp": now + max(1, expires_minutes) * 60,
    }
    if extra:
        payload.update(extra)

    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"


def decode_token(
    token: str,
    secret_key: str,
    expected_purpose: Optional[str] = None,
) -> Dict[str, Any]:
    """Valida assinatura, expiracao e finalidade de um token JWT HS256."""
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Formato de token invalido.")

    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    actual_sig = _b64url_decode(sig_b64)
    if not secrets.compare_digest(expected_sig, actual_sig):
        raise ValueError("Assinatura de token invalida.")

    payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise ValueError("Token expirado.")

    if expected_purpose is not None and payload.get("purpose") != expected_purpose:
        raise ValueError("Finalidade do token invalida.")

    return payload


def create_session_renew_token(
    watcher_id: int,
    secret_key: str,
    expires_minutes: int = 30,
) -> str:
    """Gera token temporario exclusivo para abrir a sessao ao vivo de um watcher."""
    return create_access_token(
        subject=f"watcher:{watcher_id}",
        secret_key=secret_key,
        expires_minutes=expires_minutes,
        purpose="session_renew",
        extra={"watcher_id": watcher_id},
    )


_RENEW_CODES: Dict[str, tuple[int, str, float]] = {}


def create_short_renew_code(
    watcher_id: int,
    secret_key: str,
    expires_minutes: int = 30,
) -> tuple[str, str]:
    """Gera codigo curto alfanumerico mapeado para um token temporario de renovacao."""
    now = time.time()
    expired = [k for k, (_, _, exp) in _RENEW_CODES.items() if exp < now]
    for k in expired:
        _RENEW_CODES.pop(k, None)

    token = create_session_renew_token(watcher_id, secret_key, expires_minutes=expires_minutes)
    code = secrets.token_hex(8)
    _RENEW_CODES[code] = (watcher_id, token, now + max(1, expires_minutes) * 60)
    return code, token


def resolve_short_renew_code(code: str) -> tuple[int, str]:
    """Resolve um codigo curto para (watcher_id, jwt_token) se valido e nao expirado."""
    entry = _RENEW_CODES.get(code)
    if entry is None:
        raise KeyError("Codigo de renovacao nao encontrado.")
    watcher_id, token, exp = entry
    if exp < time.time():
        _RENEW_CODES.pop(code, None)
        raise KeyError("Codigo de renovacao expirado.")
    return watcher_id, token


def verify_credentials(username: str, password: str, settings: Settings) -> bool:
    u_ok = secrets.compare_digest(username, settings.ADMIN_USERNAME)
    p_ok = secrets.compare_digest(password, settings.ADMIN_PASSWORD)
    return u_ok and p_ok


def require_admin(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    """Dependencia FastAPI que exige JWT valido de administrador."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticacao necessaria.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return decode_token(credentials.credentials, settings.SECRET_KEY, expected_purpose="admin")
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token invalido ou expirado: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
