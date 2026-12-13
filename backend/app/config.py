"""Application settings, read from environment variables and the repo-root .env."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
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

    # Feature 002: Case Q&A Assistant. The key lives only in .env (never committed).
    anthropic_api_key: str = ""
    assistant_model: str = "claude-opus-5-5"
    # None means "on when a key is configured" (constitution V).
    assistant_enabled_override: bool | None = Field(default=None, alias="ASSISTANT_ENABLED")
    assistant_timeout_seconds: float = 60.0
    mcp_timeout_seconds: float = 10.0
    data_dir: Path = _LEGALDESK_ROOT / "data"

    @property
    def assistant_enabled(self) -> bool:
        if self.assistant_enabled_override is not None:
            return self.assistant_enabled_override and bool(self.anthropic_api_key)
        return bool(self.anthropic_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
