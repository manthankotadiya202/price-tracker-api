from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """App configuration, read from environment variables (or a local `.env` file)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = Field(
        default="postgresql+psycopg://tracker:tracker@localhost:5432/tracker",
        description="SQLAlchemy URL for PostgreSQL.",
    )
    api_key: SecretStr = Field(
        default=SecretStr(""),
        description="Key for the X-API-Key header on write requests. Empty disables writes.",
    )
    environment: str = Field(default="development")

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        """Hosting providers (Neon, Vercel, Heroku) give plain `postgres://` URLs.
        SQLAlchemy needs the driver named, so point them at psycopg 3."""
        return normalize_database_url(value)


def normalize_database_url(url: str) -> str:
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url.removeprefix(prefix)
    return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
