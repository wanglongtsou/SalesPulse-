"""FastAPI runtime settings for SalesPulse."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_mode: str = "local"  # local | demo
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8001
    session_secret_key: str = "salespulse-dev-secret-change-in-production"
    session_cookie_name: str = "salespulse_session"
    cors_origins: str = "http://127.0.0.1:3001,http://localhost:3001"
    database_url: str | None = None
    demo_sqlite_path: str = "data/demo/salespulse_demo.sqlite"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_demo_mode(self) -> bool:
        return self.app_mode.lower() == "demo"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
