from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuracoes centrais da aplicacao carregadas via ambiente."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Auto Notifier API"
    DATABASE_URL: str = "sqlite:///./data/auto_notifier.db"
    SECRET_KEY: str = "dev-insecure-change-me-in-production-32bytes"
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "admin123"
    PUBLIC_BASE_URL: str = "http://localhost:4200"
    JWT_EXPIRE_HOURS: int = 24
    BATCH_NOTIFICATION_DELAY_SECONDS: float = 1.5
    MAX_CONCURRENT_BROWSERS: int = 1
    CORS_ORIGINS: List[str] = ["http://localhost:4200", "http://localhost"]
    RUN_HISTORY_RETENTION: int = 100
    SCHEDULER_ENABLED: bool = True
    HTTP_TIMEOUT_SECONDS: float = 30.0
    WA_BRIDGE_URL: str = "http://whatsapp:3000"
    WA_BASIC_AUTH: str = ""
    WA_DEVICE_ID: str = "default"
    TRILHOS_AGORA_API_KEY: str = ""

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    def ensure_sqlite_dir(self) -> None:
        if not self.is_sqlite or ":memory:" in self.DATABASE_URL:
            return
        raw_path = self.DATABASE_URL.replace("sqlite:///", "", 1)
        db_path = Path(raw_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
