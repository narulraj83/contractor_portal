"""Application settings, loaded from environment variables / .env (never hardcoded secrets)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "CLMS Contractor Self-Service Portal"
    environment: str = Field(default="development", description="development | test | production")
    api_prefix: str = "/api/v1"

    # Database
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'cssp.db').as_posix()}"
    sql_echo: bool = False

    # Security
    secret_key: str = Field(default="", description="JWT signing key; required")
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 7
    refresh_cookie_name: str = "cssp_refresh"
    cookie_secure: bool = False
    pii_encryption_keys: str = Field(default="", description="Comma separated Fernet keys, newest first")
    max_failed_logins: int = 5
    lockout_minutes: int = 15
    cors_origins: str = "http://localhost:5180,http://127.0.0.1:5180"
    allow_self_registration: bool = True

    # Files
    upload_dir: Path = BACKEND_DIR / "uploads"
    max_upload_mb: int = 10

    # Time
    app_timezone: str = "Asia/Kolkata"

    # Email (optional). Without SMTP host, emails are written to the outbox folder.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    mail_from: str = "no-reply@cssp.local"
    email_outbox_dir: Path = BACKEND_DIR / "data" / "outbox"

    # Scheduler
    scheduler_enabled: bool = True
    expiry_job_hour: int = 6

    # AI
    ai_provider: str = Field(default="none", description="none | rules")

    @field_validator("upload_dir", "email_outbox_dir", mode="before")
    @classmethod
    def _resolve_path(cls, v: str | Path) -> Path:
        p = Path(v)
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    def validate_runtime(self) -> None:
        if not self.secret_key or len(self.secret_key) < 32:
            raise RuntimeError(
                "SECRET_KEY must be set (>= 32 chars). Copy .env.example to .env "
                "or run scripts/setup_backend.ps1."
            )
        if self.is_production and not self.cookie_secure:
            raise RuntimeError("COOKIE_SECURE must be true in production.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
