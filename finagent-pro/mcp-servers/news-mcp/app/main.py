from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.config import settings
from app.cache import cache
from app.router import router

@asynccontextmanager
async def lifespan(app: FastAPI):
    await cache.connect()
    yield
    await cache.disconnect()

app = FastAPI(
    title="FinAgent Pro — News MCP",
    description="Provides real-time financial news searching, macro feed, and earnings-related news.",
    version="0.1.0",
    lifespan=lifespan
)

app.include_router(router)

@app.get("/health", tags=["system"])
async def health():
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
        "provider": settings.NEWS_API_PROVIDER,
        "redis": redis_status
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8091)
