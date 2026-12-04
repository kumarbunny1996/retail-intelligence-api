
from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: SecretStr = Field(
        validation_alias="GEMINI_API_KEY"
    )

    gemini_model: str = Field(
        default="gemini-3.5-flash-lite",
        validation_alias="GEMINI_MODEL",
    )

    gemini_timeout: float = Field(
        default=20.0,
        gt=0,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
