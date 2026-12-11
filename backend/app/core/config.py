"""Environment-based application configuration using Pydantic Settings."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Aangan Voice AI"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_base_url: str = "http://localhost:8000"
    frontend_url: str = "http://localhost:5173"
    debug: bool = False
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = Field(
        default="postgresql+psycopg://aangan:changeme_local_only@localhost:5432/aangan_voice_ai",
        description="SQLAlchemy database connection URI.",
    )

    retell_api_key: str = ""
    retell_webhook_secret: str = ""
    retell_agent_id: str = ""
    retell_from_number: str = ""
    retell_base_url: str = "https://api.retellai.com"
    retell_agent_name: str = "Ananya"
    retell_agent_gender: Literal["female", "male"] = "female"
    retell_voice_id_en: str = "11labs-Adrian"
    retell_voice_id_hi: str = "11labs-Ananya"
    retell_webhook_url: str = ""
    retell_custom_function_base_url: str = ""
    retell_request_timeout_seconds: float = 10.0

    # Security & Privacy
    admin_api_key: str = ""
    data_retention_days: int = Field(default=90, ge=1, le=3650)

    # Assignment Submission & Recording Export
    submission_output_dir: str = "Aangan_Capital_LAP_Submission"
    prompt_version: str = "1.0.0"

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
