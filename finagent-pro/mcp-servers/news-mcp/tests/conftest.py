import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from fastapi import FastAPI
from httpx import AsyncClient
from app.main import app
from app.router import get_client
from app.client import NewsClient
from app.cache import cache

@pytest.fixture(scope="session")
def event_loop():
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
    yield loop
    loop.close()

# Inject dummy CacheManager client
@pytest.fixture(autouse=True)
def mock_cache_client(monkeypatch):
    mock_store = {}
    async def mock_get(key: str):
        return mock_store.get(key)
    async def mock_set(key: str, value: any, expire: int = 300):
        mock_store[key] = value
    monkeypatch.setattr(cache, "get", mock_get)
    monkeypatch.setattr(cache, "set", mock_set)
    return mock_store

@pytest.fixture
def mock_news_client() -> AsyncMock:
    client = AsyncMock(spec=NewsClient)
    client.search_news.return_value = {
        "articles": [
            {
                "headline": "Mocked News Headline",
                "url": "https://example.com/mock",
                "source": "MockSource",
                "published_at": "2026-06-11T12:00:00Z",
                "snippet": "Mocked snippet content."
            }
        ],
        "total_found": 1
    }
    client.get_market_news.return_value = {
        "articles": [
            {
                "headline": "Mocked Market Headline",
                "url": "https://example.com/market-mock",
                "source": "MarketSource",
                "published_at": "2026-06-11T12:00:00Z",
                "snippet": "Mocked market snippet."
            }
        ]
    }
    client.get_earnings_news.return_value = {
        "earnings": [
            {
                "date": "2026-06-11",
                "eps_actual": None,
                "eps_estimate": None,
                "surprise_pct": None,
                "headline": "Mocked Earnings Headline",
                "url": "https://example.com/earnings-mock"
            }
        ]
    }
    return client

@pytest.fixture
async def client(mock_news_client) -> AsyncClient:
    app.dependency_overrides[get_client] = lambda: mock_news_client
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
