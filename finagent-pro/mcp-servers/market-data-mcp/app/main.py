from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.config import settings
from app.cache import cache
from app.router import router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: connect to Redis
    await cache.connect()
    yield
    # Shutdown: disconnect from Redis
    await cache.disconnect()

app = FastAPI(
    title="FinAgent Pro — Market Data MCP",
    description="Provides real-time and historical market data, indicators, and sector performance metrics.",
    version="0.1.0",
    lifespan=lifespan
)

# Register tools router
app.include_router(router)

@app.get("/health", tags=["system"])
async def health():
    # Attempt to ping Redis to check infrastructure health
    redis_status = "connected"
    if cache.client:
        try:
            await cache.client.ping()
        except Exception:
            redis_status = "disconnected"
    else:
        redis_status = "not_initialized"
        
    return {
        "status": "healthy",
        "provider": settings.MARKET_DATA_PROVIDER,
        "redis": redis_status
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8090)
