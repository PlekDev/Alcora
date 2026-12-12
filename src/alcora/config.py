"""Configuración leída de `.env` y variables de entorno."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

API_KEY_FIELDS = {
    "anthropic": "anthropic_api_key",
    "openai": "openai_api_key",
    "google_genai": "google_api_key",
    "google": "google_api_key",
    "gemini": "google_api_key",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    llm_provider: str = "anthropic"
    llm_model: str = "claude-sonnet-5-5"
    llm_temperature: float = 0.0
    llm_max_retries: int = 1  # reintentos si el JSON no valida
    llm_timeout_s: float = 60.0
    # None = automático: se usa el LLM si hay llave del proveedor. false = modo sin LLM.
    llm_enabled: bool | None = None

    anthropic_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    google_api_key: SecretStr | None = None

    checkpoint_db: Path = Path("data/checkpoints.sqlite")
    uploads_dir: Path = Path("data/uploads")
    output_dir: Path = Path("salidas")
    chroma_dir: Path = Path("data/chroma")

    cors_origins: str = "http://localhost:3000"  # separados por coma
    max_upload_mb: int = 20
    allowed_content_types: str = "application/pdf,image/png,image/jpeg,image/webp,text/plain"

    max_review_rounds: int = 2  # vueltas revisor → redactor
    max_interview_turns: int = 3  # mensajes del usuario antes de seguir aunque falten datos

    @property
    def llm_api_key(self) -> SecretStr | None:
        field = API_KEY_FIELDS.get(self.llm_provider)
        value = getattr(self, field) if field else None
        return value if isinstance(value, SecretStr) and value.get_secret_value() else None

    @property
    def llm_active(self) -> bool:
        if self.llm_enabled is not None:
            return self.llm_enabled
        return self.llm_api_key is not None

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def allowed_content_type_set(self) -> set[str]:
        return {t.strip() for t in self.allowed_content_types.split(",") if t.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
