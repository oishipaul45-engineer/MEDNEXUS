from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "MEDNEXUS API"
    app_version: str = "0.3.0"
    phase: int = 3
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"
    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    sqlite_db_path: str = "./data/mednexus.db"
    models_dir: str = "./trained_models"
    default_random_seed: int = 42

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        """Return parsed list of allowed CORS origins."""
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    @property
    def resolved_db_path(self) -> Path:
        """Resolve SQLite database path relative to backend root if not absolute."""
        raw = Path(self.sqlite_db_path)
        if raw.is_absolute():
            return raw
        return (BACKEND_ROOT / raw).resolve()

    @property
    def resolved_models_dir(self) -> Path:
        """Resolve trained model artifact directory relative to backend root."""
        raw = Path(self.models_dir)
        if raw.is_absolute():
            return raw
        return (BACKEND_ROOT / raw).resolve()


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
