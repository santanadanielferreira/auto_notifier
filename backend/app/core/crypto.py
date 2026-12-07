from __future__ import annotations

import base64
import hashlib
import json
from typing import Any, Dict

from cryptography.fernet import Fernet, InvalidToken


def _derive_fernet(secret_key: str) -> Fernet:
    digest = hashlib.sha256(secret_key.encode("utf-8")).digest()
    fernet_key = base64.urlsafe_b64encode(digest)
    return Fernet(fernet_key)


def encrypt_dict(payload: Dict[str, Any], secret_key: str) -> str:
    """Criptografa um dicionario JSON com Fernet."""
    fernet = _derive_fernet(secret_key)
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return fernet.encrypt(raw).decode("utf-8")


def decrypt_dict(token: str | None, secret_key: str) -> Dict[str, Any]:
    """Descriptografa um token Fernet para dicionario JSON."""
    if not token:
        return {}
    fernet = _derive_fernet(secret_key)
    try:
        raw = fernet.decrypt(token.encode("utf-8"))
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, dict) else {}
    except (InvalidToken, json.JSONDecodeError) as exc:
        raise ValueError("Nao foi possivel descriptografar os dados com a SECRET_KEY atual.") from exc
