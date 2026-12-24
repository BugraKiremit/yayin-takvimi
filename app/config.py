"""Ortam değişkenlerinden okunan uygulama ayarları."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field


def _env(name: str, default: str):
    return field(default_factory=lambda: os.getenv(name, default))


@dataclass(frozen=True)
class Settings:
    env: str = _env("APP_ENV", "development")
    version: str = _env("APP_VERSION", "0.1.0")
    commit: str = field(
        default_factory=lambda: os.getenv("RENDER_GIT_COMMIT", os.getenv("GIT_COMMIT", "local"))
    )
    database_url: str = _env("DATABASE_URL", "sqlite:///./yayin.db")
    secret_key: str = field(
        default_factory=lambda: os.getenv("SECRET_KEY") or secrets.token_urlsafe(32)
    )
    editor_password: str = _env("EDITOR_PASSWORD", "yayin-demo")
    log_level: str = _env("LOG_LEVEL", "INFO")
    seed_demo: bool = field(
        default_factory=lambda: os.getenv("SEED_DEMO", "true").lower() in {"1", "true"}
    )

    @property
    def is_production(self) -> bool:
        return self.env == "production"
