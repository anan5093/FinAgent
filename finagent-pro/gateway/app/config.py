"""Gateway service configuration — all environment variables loaded here.

Rule: Do NOT call os.getenv() anywhere else in the codebase.
Always import settings from this module.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration for the gateway service, loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────────────────────
    app_env: Literal["development", "staging", "production"] = "development"
    app_debug: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # ── Database ─────────────────────────────────────────────────────────────
    database_url: str = Field(
        ...,
        description="Async PostgreSQL URL (postgresql+asyncpg://...)",
    )

    # ── Redis ────────────────────────────────────────────────────────────────
    redis_url: str = Field(
        ...,
        description="Redis connection URL (redis://:password@host:port/db)",
    )

    # ── JWT ──────────────────────────────────────────────────────────────────
    jwt_secret_key: str = Field(
        ...,
        min_length=32,
        description="JWT signing secret — minimum 32 characters",
    )
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 7

    # ── Downstream service URLs ───────────────────────────────────────────────
    orchestrator_url: str = Field(
        default="http://localhost:8081",
        description="URL of the Research Orchestrator service",
    )
    news_mcp_url: str = Field(
        default="http://localhost:8091",
        description="URL of the News MCP server",
    )
    rag_service_url: str = Field(
        default="http://localhost:8094",
        description="URL of the RAG service",
    )

    # ── LLM (for injection filter layer 2) ───────────────────────────────────
    # REQUIRES: obtain API key from https://console.anthropic.com — see README.md
    anthropic_api_key: str | None = Field(
        default=None,
        description="Anthropic API key for Claude-based injection detection",
    )
    # REQUIRES: obtain API key from https://platform.openai.com — see README.md
    openai_api_key: str | None = Field(
        default=None,
        description="OpenAI API key — fallback LLM for injection detection",
    )

    # ── OpenTelemetry ─────────────────────────────────────────────────────────
    otel_exporter_otlp_endpoint: str | None = Field(
        default=None,
        description="OTel collector gRPC endpoint (e.g. http://localhost:4317)",
    )
    otel_service_name: str = "finagent-gateway"

    # ── Rate limiting ─────────────────────────────────────────────────────────
    rate_limit_authenticated_rpm: int = Field(
        default=100,
        description="Max requests per minute for authenticated users",
    )
    rate_limit_unauthenticated_rpm: int = Field(
        default=10,
        description="Max requests per minute for unauthenticated IPs",
    )

    # ── File upload ───────────────────────────────────────────────────────────
    max_upload_size_bytes: int = Field(
        default=50 * 1024 * 1024,  # 50 MB
        description="Maximum file upload size in bytes",
    )
    allowed_document_types: list[str] = Field(
        default=["application/pdf", "text/plain"],
        description="Allowed MIME types for document uploads",
    )

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_secret(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters long")
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance.

    Using lru_cache ensures settings are loaded once and reused.
    """
    return Settings()
