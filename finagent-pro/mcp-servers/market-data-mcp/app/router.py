from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any
from app.config import settings
from app.cache import cache
from app.providers.base import MarketDataProvider
from app.providers.yfinance_dev import YFinanceDevProvider
from app.providers.alpha_vantage import AlphaVantageProvider
from app.schemas import (
    PriceRequest, PriceResponse,
    HistoricalRequest, HistoricalResponse,
    IndicatorsRequest, IndicatorsResponse,
    SectorPerformanceRequest, SectorPerformanceResponse
)

router = APIRouter(prefix="/tools", tags=["tools"])

def get_provider() -> MarketDataProvider:
    # Use Alpha Vantage only if configured and API key is set
    if settings.MARKET_DATA_PROVIDER == "alpha_vantage" and settings.MARKET_DATA_API_KEY:
        return AlphaVantageProvider(settings.MARKET_DATA_API_KEY)
    return YFinanceDevProvider()

@router.post("/get_price", response_model=PriceResponse)
async def get_price(req: PriceRequest, provider: MarketDataProvider = Depends(get_provider)):
    symbol = req.symbol.strip().upper()
    cache_key = f"mcp:price:{symbol}"
    
    # Try cache
    cached = await cache.get(cache_key)
    if cached:
        return cached
        
    try:
        data = await provider.get_price(symbol)
        await cache.set(cache_key, data, expire=30)  # TTL = 30 seconds
        return data
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/get_historical", response_model=HistoricalResponse)
async def get_historical(req: HistoricalRequest, provider: MarketDataProvider = Depends(get_provider)):
    symbol = req.symbol.strip().upper()
    period = req.period.strip().lower()
    interval = req.interval.strip().lower()
    cache_key = f"mcp:historical:{symbol}:{period}:{interval}"
    
    cached = await cache.get(cache_key)
    if cached:
        return cached
        
    try:
        data = await provider.get_historical(symbol, period, interval)
        await cache.set(cache_key, data, expire=300)  # TTL = 5 minutes
        return data
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/get_indicators", response_model=IndicatorsResponse)
async def get_indicators(req: IndicatorsRequest, provider: MarketDataProvider = Depends(get_provider)):
    symbol = req.symbol.strip().upper()
    period = req.period.strip().lower()
    # Cache key holds the raw calculation for all indicators (not just the requested ones)
    cache_key = f"mcp:indicators:{symbol}:{period}"
    
    cached = await cache.get(cache_key)
    if cached:
        # Filter cached results to match requested indicators
        filtered = {}
        for ind in req.indicators:
            ind_lower = ind.lower()
            if ind_lower in cached["indicators"]:
                filtered[ind_lower] = cached["indicators"][ind_lower]
        return {"symbol": symbol, "indicators": filtered}
        
    try:
        # Fetch indicator data (automatically computes all indicators)
        data = await provider.get_indicators(symbol, ["RSI", "MACD", "EMA_50", "EMA_200", "BB", "SMA_200"], period)
        await cache.set(cache_key, data, expire=300)  # TTL = 5 minutes
        
        # Filter down to the user's specific request
        filtered = {}
        for ind in req.indicators:
            ind_lower = ind.lower()
            if ind_lower in data["indicators"]:
                filtered[ind_lower] = data["indicators"][ind_lower]
        return {"symbol": symbol, "indicators": filtered}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/get_sector_performance", response_model=SectorPerformanceResponse)
async def get_sector_performance(req: SectorPerformanceRequest, provider: MarketDataProvider = Depends(get_provider)):
    period = req.period.strip().lower()
    cache_key = f"mcp:sector:{period}"
    
    cached = await cache.get(cache_key)
    if cached:
        return cached
        
    try:
        data = await provider.get_sector_performance(period)
        await cache.set(cache_key, data, expire=900)  # TTL = 15 minutes
        return data
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
