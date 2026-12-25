from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PLACEHOLDERS = ("change-me", "changeme", "dev-", "replace-me")

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
OUTBOX_DIR = ROOT / "outbox"
UPLOADS_DIR = ROOT / "uploads"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TALENT_", env_file=".env", extra="ignore")

    secret_key: str = Field(min_length=32)
    database_url: str = f"sqlite:///{DATA_DIR / 'talenttrack.db'}"
    token_expire_minutes: int = 1440
    booking_token_days: int = 14
    retention_days_default: int = 365
    cors_origins: str = "http://127.0.0.1:5204,http://localhost:5204"
    company_name: str = "Demo Talent srl"
    seed_demo_data: bool = False
    # Shared password for the demo users; a random one is generated when empty
    demo_password: str = ""
    login_max_failures: int = 5
    login_window_seconds: int = 900
    max_upload_bytes: int = 5 * 1024 * 1024
    apply_max_per_hour: int = 30

    @field_validator("secret_key")
    @classmethod
    def _no_placeholder(cls, value: str) -> str:
        if any(p in value.lower() for p in _PLACEHOLDERS):
            raise ValueError("secret_key must not be a placeholder value")
        return value


@lru_cache
def get_settings() -> Settings:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTBOX_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    return Settings()  # type: ignore[call-arg]
