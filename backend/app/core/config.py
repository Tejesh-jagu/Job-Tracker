"""Application settings loaded from environment variables."""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime configuration for the JobTrack API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = "JobTrack API"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: Literal["development", "test", "staging", "production"] = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/jobtrack"
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_ECHO: bool = False

    CORS_ORIGINS: Annotated[list[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: list[str] = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
    CORS_ALLOW_HEADERS: list[str] = [
        "Authorization",
        "Content-Type",
        "Accept",
        "X-Request-ID",
        "X-CSRF-Token",
    ]

    SESSION_EXPIRE_DAYS: int = 7
    SESSION_COOKIE_NAME: str = "jobtrack_session"
    CSRF_COOKIE_NAME: str = "jobtrack_csrf"
    CSRF_HEADER_NAME: str = "X-CSRF-Token"
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    COOKIE_SECURE: bool | None = None

    FRONTEND_APP_URL: str = "http://localhost:5173"
    GOOGLE_CLIENT_ID: str | None = None
    GOOGLE_CLIENT_SECRET: str | None = None
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/v1/gmail/callback"
    GMAIL_TOKEN_ENCRYPTION_KEY: str | None = None
    GMAIL_OAUTH_STATE_COOKIE_NAME: str = "jobtrack_gmail_oauth_state"
    GMAIL_OAUTH_STATE_EXPIRE_MINUTES: int = 10
    GMAIL_SYNC_ENABLED: bool = True
    GMAIL_SYNC_INTERVAL_SECONDS: int = 900
    REMINDER_CHECK_ENABLED: bool = True
    REMINDER_CHECK_INTERVAL_SECONDS: int = 300

    @property
    def is_cookie_secure(self) -> bool:
        """Use Secure cookies automatically in staging/production unless overridden."""
        if self.COOKIE_SECURE is not None:
            return self.COOKIE_SECURE
        return self.ENVIRONMENT in {"staging", "production"}

    @property
    def is_gmail_oauth_configured(self) -> bool:
        """Return True when Google OAuth client credentials are configured."""
        return bool(
            self.GOOGLE_CLIENT_ID
            and self.GOOGLE_CLIENT_ID.strip()
            and self.GOOGLE_CLIENT_SECRET
            and self.GOOGLE_CLIENT_SECRET.strip()
        )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        """Parse comma-separated or list-valued CORS origins and reject wildcards with credentials."""
        if isinstance(value, str):
            origins = [origin.strip().rstrip("/") for origin in value.split(",") if origin.strip()]
        else:
            origins = [str(origin).strip().rstrip("/") for origin in value if str(origin).strip()]

        if "*" in origins:
            raise ValueError("Wildcard '*' is not permitted in CORS_ORIGINS when credentials are enabled.")
        return origins


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()


settings = get_settings()

