import pytest
import asyncio
import pandas as pd
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi import FastAPI
from httpx import AsyncClient
from app.main import app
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
def mock_ticker():
    # Construct mock pandas dataframes
    dates = [pd.Timestamp("2026-03-31")]
    
    inc_df = pd.DataFrame(
        [[15000.0], [3000.0], [15.0], [3500.0]],
        index=["Total Revenue", "Net Income", "Diluted EPS", "EBITDA"],
        columns=dates
    )
    bal_df = pd.DataFrame(
        [[50000.0], [2000.0], [40000.0], [5000.0]],
        index=["Total Assets", "Total Debt", "Stockholders Equity", "Cash"],
        columns=dates
    )
    cf_df = pd.DataFrame(
        [[4000.0], [-800.0]],
        index=["Operating Cash Flow", "Capital Expenditure"],
        columns=dates
    )
    
    ticker_instance = MagicMock()
    ticker_instance.quarterly_income_stmt = inc_df
    ticker_instance.quarterly_balance_sheet = bal_df
    ticker_instance.quarterly_cashflow = cf_df
    
    ticker_instance.info = {
        "longName": "Infosys Limited",
        "sector": "Technology",
        "industry": "Information Technology Services",
        "marketCap": 80000000000.0,
        "longBusinessSummary": "Description",
        "exchange": "BSE",
        "trailingPE": 25.4,
        "priceToBook": 4.2,
        "returnOnEquity": 0.221,
        "returnOnAssets": 0.10,
        "debtToEquity": 5.0,
        "currentRatio": 2.1,
        "interestCoverage": 15.2,
        "dividendYield": 0.015,
        "revenueGrowth": 0.121,
        "earningsGrowth": 0.105
    }
    
    return ticker_instance

@pytest.fixture(autouse=True)
def patch_yfinance(mock_ticker):
    with patch("app.router.yf.Ticker", return_value=mock_ticker) as mock_class:
        yield mock_class

@pytest.fixture
async def client() -> AsyncClient:
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac
