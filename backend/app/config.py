"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve project root (.env may live in repo root or backend/)
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """Typed runtime configuration for Hirelytics."""

    model_config = SettingsConfigDict(
        env_file=[str(_PROJECT_ROOT / ".env"), str(_BACKEND_ROOT / ".env")],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Google Gemini
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-2.5-flash", alias="GEMINI_MODEL")

    # Adzuna Jobs API
    adzuna_app_id: str = Field(default="", alias="ADZUNA_APP_ID")
    adzuna_app_key: str = Field(default="", alias="ADZUNA_APP_KEY")
    adzuna_country: str = Field(default="us", alias="ADZUNA_COUNTRY")
    adzuna_base_url: str = Field(
        default="https://api.adzuna.com/v1/api/jobs",
        alias="ADZUNA_BASE_URL",
    )

    # Agent & Analysis thresholds
    target_posting_count: int = Field(default=30, ge=1, alias="TARGET_POSTING_COUNT")
    max_search_retries: int = Field(default=2, ge=0, le=2, alias="MAX_SEARCH_RETRIES")
    batch_size: int = Field(default=200, ge=1, le=200, alias="BATCH_SIZE")
    api_timeout_seconds: float = Field(default=15.0, gt=0, alias="API_TIMEOUT_SECONDS")

    # Confidence thresholds
    high_confidence_min_postings: int = Field(default=25, ge=1)
    medium_confidence_min_postings: int = Field(default=10, ge=1)
    high_confidence_min_employers: int = Field(default=8, ge=1)
    medium_confidence_min_employers: int = Field(default=3, ge=1)
    high_confidence_min_salary_disclosure: float = Field(default=0.4, ge=0.0, le=1.0)
    medium_confidence_min_salary_disclosure: float = Field(default=0.15, ge=0.0, le=1.0)

    # Server
    backend_host: str = Field(default="0.0.0.0", alias="BACKEND_HOST")
    backend_port: int = Field(default=8000, alias="BACKEND_PORT")
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="CORS_ORIGINS",
    )
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def has_gemini_credentials(self) -> bool:
        key = self.gemini_api_key.strip()
        return bool(key) and key != "your_gemini_api_key_here"

    @property
    def has_adzuna_credentials(self) -> bool:
        app_id = self.adzuna_app_id.strip()
        app_key = self.adzuna_app_key.strip()
        return (
            bool(app_id)
            and bool(app_key)
            and app_id != "your_adzuna_app_id_here"
            and app_key != "your_adzuna_app_key_here"
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
