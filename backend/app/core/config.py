from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]
_DEFAULT_DEV_JWT_SECRET = "dev-only-insecure-change-me-zabhrix-jwt-secret-key"


class Settings(BaseSettings):
    DATABASE_URL: str
    APP_ENV: str = "development"

    JWT_SECRET_KEY: str = _DEFAULT_DEV_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Allowed origins for the Stage 2 React + Vite frontend
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # Optional pluggable AI key (used in Stage 3; not required for Stage 1)
    OPENAI_API_KEY: str | None = None

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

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
