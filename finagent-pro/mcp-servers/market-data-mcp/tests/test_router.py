import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_get_price(client: AsyncClient, mock_provider):
    resp = await client.post("/tools/get_price", json={"symbol": "RELIANCE.NS"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["symbol"] == "RELIANCE.NS"
    assert data["price"] == 2850.50
    assert data["source"] == "mock_provider"
    mock_provider.get_price.assert_called_once_with("RELIANCE.NS")

@pytest.mark.asyncio
async def test_get_historical(client: AsyncClient, mock_provider):
    resp = await client.post("/tools/get_historical", json={
        "symbol": "RELIANCE.NS",
        "period": "3m",
        "interval": "1d"
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["symbol"] == "RELIANCE.NS"
    assert len(data["candles"]) == 1
    assert data["candles"][0]["close"] == 2850.5
    mock_provider.get_historical.assert_called_once_with("RELIANCE.NS", "3m", "1d")

@pytest.mark.asyncio
async def test_get_indicators(client: AsyncClient, mock_provider):
    resp = await client.post("/tools/get_indicators", json={
        "symbol": "RELIANCE.NS",
        "indicators": ["RSI", "MACD", "EMA_50"],
        "period": "3m"
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["symbol"] == "RELIANCE.NS"
    assert "rsi" in data["indicators"]
    assert "macd" in data["indicators"]
    assert "ema_50" in data["indicators"]
    assert "ema_200" not in data["indicators"] # Filtered out
    mock_provider.get_indicators.assert_called_once()

@pytest.mark.asyncio
async def test_get_sector_performance(client: AsyncClient, mock_provider):
    resp = await client.post("/tools/get_sector_performance", json={"period": "1m"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["sectors"]) == 1
    assert data["sectors"][0]["sector"] == "Technology"
    mock_provider.get_sector_performance.assert_called_once_with("1m")
