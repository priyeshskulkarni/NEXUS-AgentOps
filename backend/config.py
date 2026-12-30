"""Centralized configuration for NEXUS-AgentOps using Pydantic Settings."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    nexus_env: str = Field(default="development", alias="NEXUS_ENV")
    nexus_host: str = Field(default="127.0.0.1", alias="NEXUS_HOST")
    nexus_port: int = Field(default=8000, alias="NEXUS_PORT")
    nexus_cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
        alias="NEXUS_CORS_ORIGINS",
    )

    database_url: str = Field(
        default=f"sqlite:///{(PROJECT_ROOT / 'nexus_agentops.db').as_posix()}",
        alias="DATABASE_URL",
    )

    nexus_default_provider: str = Field(
        default="ollama", alias="NEXUS_DEFAULT_PROVIDER"
    )

    ollama_base_url: str = Field(
        default="http://127.0.0.1:11434", alias="OLLAMA_BASE_URL"
    )
    ollama_model: str = Field(default="qwen2.5:3b", alias="OLLAMA_MODEL")
    ollama_timeout_seconds: float = Field(
        default=90.0, alias="OLLAMA_TIMEOUT_SECONDS"
    )
    ollama_max_tokens: int = Field(default=300, alias="OLLAMA_MAX_TOKENS")

    azure_foundry_endpoint: str = Field(
        default="", alias="AZURE_FOUNDRY_ENDPOINT"
    )
    azure_foundry_api_key: str = Field(
        default="", alias="AZURE_FOUNDRY_API_KEY"
    )
    azure_foundry_deployment: str = Field(
        default="gpt-4o-mini", alias="AZURE_FOUNDRY_DEPLOYMENT"
    )
    azure_foundry_api_version: str = Field(
        default="2024-10-21", alias="AZURE_FOUNDRY_API_VERSION"
    )
    azure_foundry_project_endpoint: str = Field(
        default="", alias="AZURE_FOUNDRY_PROJECT_ENDPOINT"
    )

    copilot_studio_app_id: str = Field(
        default="", alias="COPILOT_STUDIO_APP_ID"
    )
    copilot_studio_webhook_secret: str = Field(
        default="", alias="COPILOT_STUDIO_WEBHOOK_SECRET"
    )

    otel_service_name: str = Field(
        default="nexus-agentops", alias="OTEL_SERVICE_NAME"
    )
    otel_exporter_otlp_endpoint: str = Field(
        default="", alias="OTEL_EXPORTER_OTLP_ENDPOINT"
    )
    agent365_tenant_id: str = Field(
        default="00000000-0000-0000-0000-000000000000",
        alias="AGENT365_TENANT_ID",
    )
    agent365_environment: str = Field(
        default="sandbox", alias="AGENT365_ENVIRONMENT"
    )

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [
            item.strip()
            for item in self.nexus_cors_origins.split(",")
            if item.strip() and item.strip() != "*"
        ]
        return origins or ["http://localhost:5173"]

    @property
    def sample_data_dir(self) -> Path:
        return PROJECT_ROOT / "sample_data"

    @property
    def azure_foundry_configured(self) -> bool:
        return bool(
            self.azure_foundry_endpoint.strip()
            and self.azure_foundry_api_key.strip()
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings."""
    return Settings()
