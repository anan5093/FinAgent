"""Pytest configuration and shared fixtures."""

import asyncio
import os
from unittest.mock import AsyncMock, MagicMock

# Set required environment variables before importing app modules
os.environ["DATABASE_URL"] = "postgresql+asyncpg://finagent:testpass@localhost:5432/finagent"
os.environ["REDIS_URL"] = "redis://:testredispass@localhost:6379/0"
os.environ["JWT_SECRET_KEY"] = "changeme_jwt_secret_minimum_32_chars_for_tests"

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.config import Settings, get_settings
from app.dependencies import get_db, get_redis
from app.main import create_app


@pytest.fixture(scope="session")
def event_loop():
    """Create session-scoped event loop for async tests."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    """Provide settings configured for tests."""
    return Settings(
        database_url="postgresql+asyncpg://finagent:testpass@localhost:5432/finagent",
        redis_url="redis://:testredispass@localhost:6379/0",
        jwt_secret_key="changeme_jwt_secret_minimum_32_chars_for_tests",
        jwt_algorithm="HS256",
        jwt_access_token_expire_minutes=5,
        jwt_refresh_token_expire_days=1,
        app_env="development",
        app_debug=True,
    )


class MockRedisPipeline:
    """Mock Redis pipeline for rate limiting tests."""

    def __init__(self):
        self.calls = []

    def zremrangebyscore(self, *args, **kwargs):
        self.calls.append("zremrangebyscore")
        return self

    def zadd(self, *args, **kwargs):
        self.calls.append("zadd")
        return self

    def zcard(self, *args, **kwargs):
        self.calls.append("zcard")
        return self

    def expire(self, *args, **kwargs):
        self.calls.append("expire")
        return self

    async def execute(self):
        # Default behavior: request is allowed (count <= limit)
        return (0, 1, 1, True)


class MockRedis:
    """Mock Redis client."""

    def __init__(self, is_blocked=False):
        self.is_blocked = is_blocked
        self.pipeline_mock = MockRedisPipeline()

    def pipeline(self):
        # Configure return card depending on whether we want rate limit breach
        if self.is_blocked:
            async def execute_blocked():
                return (0, 1, 999, True)  # card = 999
            self.pipeline_mock.execute = execute_blocked
        return self.pipeline_mock

    async def zrange(self, *args, **kwargs):
        import time
        # Return oldest timestamp in set
        return [(b"member-id", time.time() - 30)]

    async def aclose(self):
        pass


@pytest.fixture
def mock_redis() -> MockRedis:
    """Fixture to provide an unblocked mock Redis client."""
    return MockRedis(is_blocked=False)


@pytest.fixture
def mock_db() -> AsyncMock:
    """Fixture for mocked PostgreSQL database session."""
    db = AsyncMock()
    
    # Setup default query mock returning empty results
    mock_result = MagicMock()
    mock_result.mappings.return_value.first.return_value = None
    mock_result.rowcount = 1
    
    db.execute.return_value = mock_result
    return db


@pytest.fixture
async def client(test_settings, mock_redis, mock_db) -> AsyncClient:
    """Fixture for FastAPI HTTPX AsyncClient with overridden dependencies."""
    app = create_app()
    
    # Inject mocks into app state to prevent engine/pool initialization during tests
    app.state.redis = mock_redis
    app.state.engine = AsyncMock()
    app.state.async_session_factory = MagicMock()

    # Override dependencies
    async def override_db():
        yield mock_db

    async def override_redis():
        return mock_redis

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_redis] = override_redis
    app.dependency_overrides[get_settings] = lambda: test_settings

    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
