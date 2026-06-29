import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_get_financials(client: AsyncClient):
    resp = await client.post("/tools/get_financials", json={"symbol": "INFY.NS", "periods": 1})
    assert resp.status_code == 200
    data = resp.json()
    assert data["symbol"] == "INFY.NS"
    assert data["data_unavailable"] is False
    assert len(data["income_statement"]) == 1
    assert data["income_statement"][0]["revenue"] == 15000.0
    assert data["income_statement"][0]["net_profit"] == 3000.0
    assert len(data["balance_sheet"]) == 1
    assert data["balance_sheet"][0]["total_assets"] == 50000.0
    assert len(data["cash_flow"]) == 1
    assert data["cash_flow"][0]["operating_cash_flow"] == 4000.0

@pytest.mark.asyncio
async def test_get_ratios(client: AsyncClient):
    resp = await client.post("/tools/get_ratios", json={"symbol": "INFY.NS"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["symbol"] == "INFY.NS"
    assert data["data_unavailable"] is False
    assert data["pe"] == 25.4
    assert data["pb"] == 4.2
    assert data["roe"] == pytest.approx(22.1)
    assert data["debt_equity"] == pytest.approx(0.05)

@pytest.mark.asyncio
async def test_get_company_info(client: AsyncClient):
    resp = await client.post("/tools/get_company_info", json={"symbol": "INFY.NS"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["symbol"] == "INFY.NS"
    assert data["data_unavailable"] is False
    assert data["name"] == "Infosys Limited"
    assert data["sector"] == "Technology"
    assert data["exchange"] == "BSE"
