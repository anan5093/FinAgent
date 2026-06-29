from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # LLM keys
    ANTHROPIC_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    
    # Service URLs
    MARKET_DATA_MCP_URL: str = "http://localhost:8090"
    NEWS_MCP_URL: str = "http://localhost:8091"
    FINANCE_MCP_URL: str = "http://localhost:8092"
    PORTFOLIO_MCP_URL: str = "http://localhost:8093"
    RAG_SERVICE_URL: str = "http://localhost:8094"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
