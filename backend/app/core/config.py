from pathlib import Path
import json
from typing import Annotated

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]
_DEFAULT_DEV_JWT_SECRET = "dev-only-insecure-change-me-zabhrix-jwt-secret-key"


class Settings(BaseSettings):
    DATABASE_URL: str
    APP_ENV: str = "development"

    JWT_SECRET_KEY: str = _DEFAULT_DEV_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Allowed origins for the React + Vite frontend
    # Accepts either a JSON array or a comma-separated string in env vars
    CORS_ORIGINS: Annotated[list[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # Pluggable AI configuration (auto-selects Gemini or OpenAI when key is set)
    AI_PROVIDER: str = "auto"  # auto | gemini | openai | offline
    GEMINI_API_KEY: str | None = None
    GEMINI_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    OPENAI_API_KEY: str | None = None
    OPENAI_MODEL: str = "gpt-4o-mini"

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value: object) -> object:
        """Ensure Neon/Render postgres:// URLs use the Psycopg 3 driver."""
        if isinstance(value, str):
            url = value.strip()
            if url.startswith("postgres://"):
                return "postgresql+psycopg://" + url[len("postgres://") :]
            if url.startswith("postgresql://") and not url.startswith(
                "postgresql+"
            ):
                return "postgresql+psycopg://" + url[len("postgresql://") :]
            return url
        return value

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                return json.loads(raw)
            return [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def validate_production_secrets(self):
        if (
            self.APP_ENV.lower() == "production"
            and (
                self.JWT_SECRET_KEY == _DEFAULT_DEV_JWT_SECRET
                or len(self.JWT_SECRET_KEY) < 32
            )
        ):
            raise ValueError(
                "In production, JWT_SECRET_KEY must be set to a strong "
                "secret of at least 32 characters"
            )
        return self


settings = Settings()
