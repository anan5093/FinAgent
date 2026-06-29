import json
from typing import Optional, Any
import redis.asyncio as aioredis
from app.config import settings

class CacheManager:
    def __init__(self, redis_url: str):
        self.redis_url = redis_url
        self.client: Optional[aioredis.Redis] = None

    async def connect(self):
        if not self.client:
            self.client = aioredis.from_url(self.redis_url, decode_responses=True)

    async def disconnect(self):
        if self.client:
            await self.client.close()
            self.client = None

    async def get(self, key: str) -> Optional[Any]:
        if not self.client:
            await self.connect()
        try:
            val = await self.client.get(key)
            if val:
                return json.loads(val)
        except Exception:
            # Degrade gracefully
            pass
        return None

    async def set(self, key: str, value: Any, expire: int = 300):
        if not self.client:
            await self.connect()
        try:
            await self.client.set(key, json.dumps(value), ex=expire)
        except Exception:
            # Degrade gracefully
            pass

cache = CacheManager(settings.REDIS_URL)
