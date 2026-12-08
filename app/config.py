from functools import lru_cache

from pydantic import Field, SecretStr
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


@lru_cache
def get_settings() -> Settings:
    return Settings()
