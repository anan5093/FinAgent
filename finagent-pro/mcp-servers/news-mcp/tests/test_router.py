import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_search_news(client: AsyncClient, mock_news_client):
    resp = await client.post("/tools/search_news", json={"entity": "Reliance"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_found"] == 1
    assert data["articles"][0]["headline"] == "Mocked News Headline"
    mock_news_client.search_news.assert_called_once_with("Reliance", None, None, 20)

@pytest.mark.asyncio
async def test_get_market_news(client: AsyncClient, mock_news_client):
    resp = await client.post("/tools/get_market_news", json={"category": "macro", "max_results": 10})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["articles"]) == 1
    assert data["articles"][0]["headline"] == "Mocked Market Headline"
    mock_news_client.get_market_news.assert_called_once_with("macro", 10)

@pytest.mark.asyncio
async def test_get_earnings_news(client: AsyncClient, mock_news_client):
    resp = await client.post("/tools/get_earnings_news", json={"symbol": "INFY", "periods": 3})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["earnings"]) == 1
    assert data["earnings"][0]["headline"] == "Mocked Earnings Headline"
    mock_news_client.get_earnings_news.assert_called_once_with("INFY", 3)
