from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

class PriceRequest(BaseModel):
    symbol: str = Field(..., description="Stock ticker symbol (e.g. RELIANCE.NS, INFY.NS, AAPL)")

class PriceResponse(BaseModel):
    symbol: str
    price: float
    change: float
    change_pct: float
    volume: int
    market_cap: float
    timestamp: str
    source: str

class HistoricalRequest(BaseModel):
    symbol: str = Field(..., description="Stock ticker symbol")
    period: str = Field("3m", description="Historical period: 1d, 5d, 1m, 3m, 6m, 1y, 2y, 5y, 10y, ytd, max")
    interval: str = Field("1d", description="Historical interval: 1m, 2m, 5m, 15m, 30m, 60m, 1h, 1d, 5d, 1wk, 1mo, 3mo")

class Candle(BaseModel):
    open: float
    high: float
    low: float
    close: float
    volume: int
    timestamp: str

class HistoricalResponse(BaseModel):
    symbol: str
    candles: List[Candle]

class IndicatorsRequest(BaseModel):
    symbol: str = Field(..., description="Stock ticker symbol")
    indicators: List[str] = Field(..., description="List of indicators to compute: RSI, MACD, EMA_50, EMA_200, BB, SMA_200")
    period: str = Field("3m", description="Indicator calculation context window (e.g. 3m)")

class IndicatorsResponse(BaseModel):
    symbol: str
    indicators: Dict[str, Any]

class SectorPerformanceRequest(BaseModel):
    period: str = Field("1m", description="Sector performance interval: 1d, 5d, 1m, 3m, 1y")

class SectorDetail(BaseModel):
    sector: str
    return_pct: float
    top_stocks: List[str]

class SectorPerformanceResponse(BaseModel):
    sectors: List[SectorDetail]
