"""Application settings, read from environment variables and the repo-root .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_LEGALDESK_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # Later files win: .env overrides the demo defaults in .env.example.
        env_file=(_LEGALDESK_ROOT / ".env.example", _LEGALDESK_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Runtime connects as the app role; migrations as the owner role (research R5).
    database_url: str
    database_owner_url: str
    test_database_url: str = ""
    test_database_owner_url: str = ""

    frontend_origin: str = "http://localhost:5173"
    cookie_secure: bool = True
    session_cookie_name: str = "ld_session"
    session_idle_hours: int = 8
    login_max_failures: int = 5
    login_window_minutes: int = 15

    seed_password_partner: str = ""
    seed_password_admin: str = ""
    seed_password_lawyer: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
