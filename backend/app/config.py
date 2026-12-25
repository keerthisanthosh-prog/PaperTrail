"""Application configuration loaded from environment variables."""

from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """PaperTrail backend settings."""

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # AI Provider: "groq", "gemini", or "ollama"
    ai_provider: str = "groq"

    # Groq API
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-20b"
    groq_base_url: str = "https://api.groq.com/openai/v1"

    # Google Gemini API
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash-lite"

    # Optional Local Ollama
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"

    # Storage paths
    database_path: str = "./data/papertrail.db"
    upload_dir: str = "./data/uploads"
    reports_dir: str = "./data/reports"

    # Limits & Concurrency (conservative defaults for free-tier TPM limits)
    max_upload_size_mb: int = 50
    ai_request_timeout_seconds: int = 60
    ai_max_concurrency: int = 1
    ai_rate_limit_max_retries: int = 4
    ai_min_request_interval_seconds: float = 0.25
    chunk_max_tokens: int = 1500
    chunk_overlap_tokens: int = 80
    synthesis_max_input_tokens: int = 2200
    chunk_max_chars: int = 3200
    chunk_overlap_chars: int = 250
    min_chars_per_page_for_text_pdf: int = 40

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def backend_root(self) -> Path:
        return Path(__file__).resolve().parent.parent

    @property
    def resolved_database_path(self) -> Path:
        p = Path(self.database_path)
        return p if p.is_absolute() else (self.backend_root / p).resolve()

    @property
    def resolved_upload_dir(self) -> Path:
        p = Path(self.upload_dir)
        return p if p.is_absolute() else (self.backend_root / p).resolve()

    @property
    def resolved_reports_dir(self) -> Path:
        p = Path(self.reports_dir)
        return p if p.is_absolute() else (self.backend_root / p).resolve()

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
