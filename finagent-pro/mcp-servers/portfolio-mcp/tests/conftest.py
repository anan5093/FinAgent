import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from fastapi import FastAPI
from httpx import AsyncClient
from app.main import app
from app.database import get_db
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
def mock_db() -> AsyncMock:
    db = AsyncMock()
    
    # Configure db.begin as a MagicMock so calling it returns the context manager directly
    db.begin = MagicMock()
    mock_begin = AsyncMock()
    mock_begin.__aenter__ = AsyncMock(return_value=None)
    mock_begin.__aexit__ = AsyncMock(return_value=None)
    db.begin.return_value = mock_begin
    
    # Standard execute return based on query contents
    async def mock_execute(statement, params=None):
        stmt_str = str(statement).lower()
        mock_res = MagicMock()
        
        if "select name from portfolios" in stmt_str:
            mock_res.first.return_value = ("Tech Growth Fund",)
            return mock_res
        elif "select id from portfolios" in stmt_str:
            mock_res.first.return_value = ("portfolio-id-existing",)
            return mock_res
        elif "select symbol, quantity" in stmt_str:
            # get_portfolio_history query expects 3 columns
            mock_res.all.return_value = [
                ("INFY", 10.0, 1500.0),
                ("TCS", 5.0, 3200.0)
            ]
            return mock_res
        elif "select id, symbol" in stmt_str:
            # get_holdings query expects 4 columns
            mock_res.all.return_value = [
                ("holding-id-1", "INFY", 10.0, 1500.0),
                ("holding-id-2", "TCS", 5.0, 3200.0)
            ]
            return mock_res
        elif "insert into portfolios" in stmt_str:
            mock_res.first.return_value = ("new-portfolio-uuid",)
            return mock_res
            
        mock_res.first.return_value = None
        mock_res.all.return_value = []
        return mock_res
        
    db.execute.side_effect = mock_execute
    return db

@pytest.fixture
async def client(mock_db) -> AsyncClient:
    async def override_db():
        yield mock_db
    app.dependency_overrides[get_db] = override_db
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
