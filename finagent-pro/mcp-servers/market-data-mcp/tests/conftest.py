import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from fastapi import FastAPI
from httpx import AsyncClient
from app.main import app
from app.router import get_provider
from app.providers.base import MarketDataProvider
from app.cache import cache

@pytest.fixture(scope="session")
def event_loop():
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
    yield loop
    loop.close()

class MockCache:
    def __init__(self):
        self.store = {}
    async def connect(self):
        pass
    async def disconnect(self):
        pass
    async def get(self, key: str):
        return self.store.get(key)
    async def set(self, key: str, value: Any, expire: int = 300):
        self.store[key] = value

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
def mock_provider() -> AsyncMock:
    provider = AsyncMock(spec=MarketDataProvider)
    # Default mocks
    provider.get_price.return_value = {
        "symbol": "RELIANCE.NS",
        "price": 2850.50,
        "change": 12.30,
        "change_pct": 0.43,
        "volume": 3200000,
        "market_cap": 19300000000000,
        "timestamp": "2026-06-10T10:30:00+05:30",
        "source": "mock_provider"
    }
    provider.get_historical.return_value = {
        "symbol": "RELIANCE.NS",
        "candles": [
            {"open": 2840.0, "high": 2860.0, "low": 2835.0, "close": 2850.5, "volume": 3200000, "timestamp": "2026-06-10T00:00:00"}
        ]
    }
    provider.get_indicators.return_value = {
        "symbol": "RELIANCE.NS",
        "indicators": {
            "rsi": 54.3,
            "macd": {"value": 1.2, "signal": 0.8, "histogram": 0.4},
            "ema_50": 2840.5,
            "ema_200": 2750.2,
            "bb": {"upper": 2900.0, "middle": 2820.0, "lower": 2740.0},
            "sma_200": 2720.5
        }
    }
    provider.get_sector_performance.return_value = {
        "sectors": [
            {"sector": "Technology", "return_pct": 5.4, "top_stocks": ["INFY", "TCS"]}
        ]
    }
    return provider

@pytest.fixture
async def client(mock_provider) -> AsyncClient:
    # Override provider dependency
    app.dependency_overrides[get_provider] = lambda: mock_provider
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
