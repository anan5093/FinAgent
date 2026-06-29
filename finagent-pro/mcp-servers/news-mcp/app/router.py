from fastapi import APIRouter, Depends, HTTPException, status
import hashlib
from app.config import settings
from app.cache import cache
from app.client import NewsClient
from app.schemas import (
    SearchNewsRequest, SearchNewsResponse,
    MarketNewsRequest, MarketNewsResponse,
    EarningsNewsRequest, EarningsNewsResponse
)

router = APIRouter(prefix="/tools", tags=["tools"])

def get_client() -> NewsClient:
    return NewsClient(settings.NEWS_API_PROVIDER, settings.NEWS_API_KEY)

@router.post("/search_news", response_model=SearchNewsResponse)
async def search_news(req: SearchNewsRequest, client: NewsClient = Depends(get_client)):
    entity = req.entity.strip()
    from_date = req.from_date.strip() if req.from_date else "none"
    to_date = req.to_date.strip() if req.to_date else "none"
    
    # Generate clean cache key. Hash the entity to keep key length reasonable
    entity_hash = hashlib.md5(entity.lower().encode("utf-8")).hexdigest()
    cache_key = f"mcp:news:search:{entity_hash}:{from_date}:{to_date}"
    
    cached = await cache.get(cache_key)
    if cached:
        return cached
        
    try:
        data = await client.search_news(entity, req.from_date, req.to_date, req.max_results)
        await cache.set(cache_key, data, expire=900)  # TTL = 15 minutes
        return data
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/get_market_news", response_model=MarketNewsResponse)
async def get_market_news(req: MarketNewsRequest, client: NewsClient = Depends(get_client)):
    category = req.category.strip().lower()
    cache_key = f"mcp:news:market:{category}"
    
    cached = await cache.get(cache_key)
    if cached:
        return cached
        
    try:
        data = await client.get_market_news(category, req.max_results)
        await cache.set(cache_key, data, expire=600)  # TTL = 10 minutes
        return data
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/get_earnings_news", response_model=EarningsNewsResponse)
async def get_earnings_news(req: EarningsNewsRequest, client: NewsClient = Depends(get_client)):
    symbol = req.symbol.strip().upper()
    cache_key = f"mcp:news:earnings:{symbol}"
    
    cached = await cache.get(cache_key)
    if cached:
        return cached
        
    try:
        data = await client.get_earnings_news(symbol, req.periods)
        await cache.set(cache_key, data, expire=1800)  # TTL = 30 minutes
        return data
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
