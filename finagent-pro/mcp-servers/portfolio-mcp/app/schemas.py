from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

class HoldingsRequest(BaseModel):
    portfolio_id: str = Field(..., description="UUID of the portfolio to fetch holdings for")

class HoldingDetail(BaseModel):
    id: str
    symbol: str
    quantity: float
    avg_cost: float

class HoldingsResponse(BaseModel):
    portfolio_id: str
    portfolio_name: str
    holdings: List[HoldingDetail]

class SaveHolding(BaseModel):
    symbol: str = Field(..., description="Stock symbol (e.g. INFY.NS)")
    quantity: float = Field(..., description="Quantity of shares (>0)", gt=0)
    avg_cost: float = Field(..., description="Average buy cost (>0)", gt=0)

class SavePortfolioRequest(BaseModel):
    user_id: str = Field(..., description="UUID of the user owning the portfolio")
    name: str = Field(..., description="Name of the portfolio")
    holdings: List[SaveHolding] = Field(..., description="List of stock holdings to save")

class SavePortfolioResponse(BaseModel):
    portfolio_id: str
    status: str

class PortfolioHistoryRequest(BaseModel):
    portfolio_id: str = Field(..., description="UUID of the portfolio")
    period: str = Field("1y", description="Time period to compute history for (e.g. 1m, 3m, 6m, 1y)")

class HistoryDataPoint(BaseModel):
    date: str
    value: float

class PortfolioHistoryResponse(BaseModel):
    data_points: List[HistoryDataPoint]
