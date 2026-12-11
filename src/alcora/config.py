"""Configuración leída de `.env` y variables de entorno."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    llm_provider: str = "anthropic"
    llm_model: str = "claude-sonnet-5-5"
    llm_temperature: float = 0.0
    llm_max_retries: int = 1  # reintentos si el JSON no valida

    checkpoint_db: Path = Path("data/checkpoints.sqlite")
    uploads_dir: Path = Path("data/uploads")
    output_dir: Path = Path("salidas")
    chroma_dir: Path = Path("data/chroma")

    cors_origins: str = "http://localhost:3000"  # separados por coma
    max_upload_mb: int = 20
    allowed_content_types: str = "application/pdf,image/png,image/jpeg,image/webp,text/plain"

    max_review_rounds: int = 2  # vueltas revisor → redactor
    classifier_use_llm: bool = False  # LLM solo cuando las palabras clave no deciden

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def allowed_content_type_set(self) -> set[str]:
        return {t.strip() for t in self.allowed_content_types.split(",") if t.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
