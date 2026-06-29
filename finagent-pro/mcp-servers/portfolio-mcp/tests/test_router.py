import pytest
from httpx import AsyncClient
from unittest.mock import MagicMock, patch

original_post = AsyncClient.post

@pytest.mark.asyncio
async def test_get_holdings(client: AsyncClient, mock_db):
    resp = await client.post("/tools/get_holdings", json={"portfolio_id": "test-portfolio-uuid"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["portfolio_id"] == "test-portfolio-uuid"
    assert data["portfolio_name"] == "Tech Growth Fund"
    assert len(data["holdings"]) == 2
    assert data["holdings"][0]["symbol"] == "INFY"
    assert data["holdings"][1]["symbol"] == "TCS"

@pytest.mark.asyncio
async def test_save_portfolio(client: AsyncClient, mock_db):
    payload = {
        "user_id": "test-user-uuid",
        "name": "New Tech Fund",
        "holdings": [
            {"symbol": "INFY", "quantity": 10.0, "avg_cost": 1500.0}
        ]
    }
    resp = await client.post("/tools/save_portfolio", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["portfolio_id"] == "portfolio-id-existing"
    assert data["status"] == "updated"

@pytest.mark.asyncio
async def test_get_portfolio_history(client: AsyncClient, mock_db):
    class MockResponse:
        def __init__(self, data, status_code=200):
            self.data = data
            self.status_code = status_code
        def json(self):
            return self.data
            
    async def mock_post(self, url, *args, **kwargs):
        if "get_historical" in str(url):
            payload = kwargs.get("json", {})
            symbol = payload.get("symbol", "UNKNOWN")
            if symbol == "INFY":
                return MockResponse({
                    "symbol": "INFY",
                    "candles": [{"close": 1600.0, "timestamp": "2026-06-10T00:00:00"}]
                })
            else:
                return MockResponse({
                    "symbol": "TCS",
                    "candles": [{"close": 3300.0, "timestamp": "2026-06-10T00:00:00"}]
                })
        return await original_post(self, url, *args, **kwargs)
            
    with patch("httpx.AsyncClient.post", mock_post):
        resp = await client.post(
            "/tools/get_portfolio_history",
            json={"portfolio_id": "test-portfolio-uuid", "period": "1y"}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["data_points"]) == 1
        assert data["data_points"][0]["date"] == "2026-06-10"
        # Total portfolio value: 10 * 1600 + 5 * 3300 = 16000 + 16500 = 32500
        assert data["data_points"][0]["value"] == 32500.0
