from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
import httpx
import logging
from typing import Dict, Any, List
from app.config import settings
from app.cache import cache
from app.database import get_db
from app.schemas import (
    HoldingsRequest, HoldingsResponse, HoldingDetail,
    SavePortfolioRequest, SavePortfolioResponse, SaveHolding,
    PortfolioHistoryRequest, PortfolioHistoryResponse, HistoryDataPoint
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/tools", tags=["tools"])

@router.post("/get_holdings", response_model=HoldingsResponse)
async def get_holdings(req: HoldingsRequest, db: AsyncSession = Depends(get_db)):
    portfolio_id = req.portfolio_id.strip()
    
    try:
        # Fetch portfolio metadata
        p_res = await db.execute(
            text("SELECT name FROM portfolios WHERE id = :id"),
            {"id": portfolio_id}
        )
        p_row = p_res.first()
        if not p_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Portfolio with ID {portfolio_id} not found"
            )
            
        # Fetch holdings
        h_res = await db.execute(
            text("SELECT id, symbol, quantity, avg_cost FROM holdings WHERE portfolio_id = :portfolio_id"),
            {"portfolio_id": portfolio_id}
        )
        holdings = []
        for row in h_res.all():
            holdings.append(HoldingDetail(
                id=str(row[0]),
                symbol=row[1],
                quantity=float(row[2]),
                avg_cost=float(row[3])
            ))
            
        return HoldingsResponse(
            portfolio_id=portfolio_id,
            portfolio_name=p_row[0],
            holdings=holdings
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching holdings for portfolio {portfolio_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/save_portfolio", response_model=SavePortfolioResponse)
async def save_portfolio(req: SavePortfolioRequest, db: AsyncSession = Depends(get_db)):
    user_id = req.user_id.strip()
    name = req.name.strip()
    
    try:
        async with db.begin(): # Start a transaction
            # Check if portfolio already exists for user by name
            p_res = await db.execute(
                text("SELECT id FROM portfolios WHERE user_id = :user_id AND name = :name"),
                {"user_id": user_id, "name": name}
            )
            p_row = p_res.first()
            
            if p_row:
                portfolio_id = str(p_row[0])
                # Delete existing holdings to overwrite
                await db.execute(
                    text("DELETE FROM holdings WHERE portfolio_id = :portfolio_id"),
                    {"portfolio_id": portfolio_id}
                )
            else:
                # Create portfolio
                insert_p = await db.execute(
                    text("INSERT INTO portfolios (user_id, name) VALUES (:user_id, :name) RETURNING id"),
                    {"user_id": user_id, "name": name}
                )
                portfolio_id = str(insert_p.first()[0])
                
            # Insert new holdings
            for h in req.holdings:
                await db.execute(
                    text("INSERT INTO holdings (portfolio_id, symbol, quantity, avg_cost) "
                         "VALUES (:portfolio_id, :symbol, :quantity, :avg_cost)"),
                    {
                        "portfolio_id": portfolio_id,
                        "symbol": h.symbol.strip().upper(),
                        "quantity": h.quantity,
                        "avg_cost": h.avg_cost
                    }
                )
                
        # Invalidate portfolio history cache
        await cache.set(f"mcp:portfolio:history:{portfolio_id}:1m", None, expire=1)
        await cache.set(f"mcp:portfolio:history:{portfolio_id}:3m", None, expire=1)
        await cache.set(f"mcp:portfolio:history:{portfolio_id}:6m", None, expire=1)
        await cache.set(f"mcp:portfolio:history:{portfolio_id}:1y", None, expire=1)
        
        return SavePortfolioResponse(
            portfolio_id=portfolio_id,
            status="created" if not p_row else "updated"
        )
        
    except Exception as e:
        logger.error(f"Error saving portfolio {name} for user {user_id}: {e}")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/get_portfolio_history", response_model=PortfolioHistoryResponse)
async def get_portfolio_history(req: PortfolioHistoryRequest, db: AsyncSession = Depends(get_db)):
    portfolio_id = req.portfolio_id.strip()
    period = req.period.strip().lower()
    
    cache_key = f"mcp:portfolio:history:{portfolio_id}:{period}"
    cached = await cache.get(cache_key)
    if cached:
        return cached
        
    try:
        # 1. Fetch holdings
        h_res = await db.execute(
            text("SELECT symbol, quantity, avg_cost FROM holdings WHERE portfolio_id = :portfolio_id"),
            {"portfolio_id": portfolio_id}
        )
        holdings = [{"symbol": row[0], "quantity": float(row[1]), "avg_cost": float(row[2])} for row in h_res.all()]
        
        if not holdings:
            return PortfolioHistoryResponse(data_points=[])
            
        # 2. Fetch candles for each symbol from Market Data MCP
        stock_candles = {}
        all_dates = set()
        
        async with httpx.AsyncClient() as client:
            for h in holdings:
                symbol = h["symbol"]
                try:
                    resp = await client.post(
                        f"{settings.MARKET_DATA_MCP_URL}/tools/get_historical",
                        json={"symbol": symbol, "period": period, "interval": "1d"},
                        timeout=10.0
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        candles = data.get("candles", [])
                        stock_candles[symbol] = {}
                        for c in candles:
                            date_str = c["timestamp"][:10]
                            stock_candles[symbol][date_str] = c["close"]
                            all_dates.add(date_str)
                    else:
                        logger.warning(f"Market Data MCP returned status {resp.status_code} for {symbol}")
                        stock_candles[symbol] = {}
                except Exception as ex:
                    logger.error(f"Failed to fetch market data for {symbol}: {ex}")
                    stock_candles[symbol] = {}
                    
        # 3. Aggregate portfolio value chronologically
        sorted_dates = sorted(list(all_dates))
        data_points = []
        
        last_known_prices = {}
        for date in sorted_dates:
            total_value = 0.0
            for h in holdings:
                sym = h["symbol"]
                qty = h["quantity"]
                price = stock_candles[sym].get(date)
                
                if price is not None:
                    last_known_prices[sym] = price
                else:
                    price = last_known_prices.get(sym, h["avg_cost"])
                    
                total_value += qty * price
                
            data_points.append(HistoryDataPoint(
                date=date,
                value=round(total_value, 2)
            ))
            
        res = PortfolioHistoryResponse(data_points=data_points)
        if data_points:
            await cache.set(cache_key, res.model_dump(), expire=300) # TTL = 5 minutes
        return res
        
    except Exception as e:
        logger.error(f"Error calculating history for portfolio {portfolio_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
