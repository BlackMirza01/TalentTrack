from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
OUTBOX_DIR = ROOT / "outbox"
UPLOADS_DIR = ROOT / "uploads"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TALENT_", env_file=".env", extra="ignore")

    secret_key: str = "dev-talenttrack-secret-change-in-prod-please"
    database_url: str = f"sqlite:///{DATA_DIR / 'talenttrack.db'}"
    token_expire_minutes: int = 1440
    booking_token_days: int = 14
    retention_days_default: int = 365
    cors_origins: str = "http://127.0.0.1:5204,http://localhost:5204"
    company_name: str = "Demo Talent srl"


@lru_cache
def get_settings() -> Settings:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTBOX_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    return Settings()
