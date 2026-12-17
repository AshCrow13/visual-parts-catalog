from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings with environment override support."""

    model_config = SettingsConfigDict(
        env_prefix="CATALOG_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    data_dir: Path = BACKEND_ROOT / "data"
    db_path: Path | None = None
    uploads_dir: Path | None = None
    sample_data_dir: Path = BACKEND_ROOT / "sample_data"
    default_similarity_threshold: float = 0.65
    max_upload_bytes: int = 10 * 1024 * 1024
    api_key: str | None = None
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    @model_validator(mode="after")
    def _resolve_storage_paths(self) -> "Settings":
        if self.db_path is None:
            self.db_path = self.data_dir / "catalog.db"
        if self.uploads_dir is None:
            self.uploads_dir = self.data_dir / "uploads"
        return self
