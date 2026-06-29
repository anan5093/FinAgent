from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://finagent:changeme_strong_password@localhost:5432/finagent"
    REDIS_URL: str = "redis://localhost:6379/0"
    MARKET_DATA_MCP_URL: str = "http://localhost:8090"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
