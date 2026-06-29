import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from fastapi import FastAPI
from httpx import AsyncClient

from app.main import app
from app.router import get_redis

class MockRedis:
    def __init__(self):
        self.streams = {}
        self.expired_keys = {}

    async def xadd(self, stream_name: str, fields: dict) -> str:
        if stream_name not in self.streams:
            self.streams[stream_name] = []
        msg_id = f"{len(self.streams[stream_name])+1}-0"
        self.streams[stream_name].append((msg_id, fields))
        return msg_id

    async def expire(self, key: str, seconds: int):
        self.expired_keys[key] = seconds
        return True

    async def xread(self, streams: dict, count: int = None, block: int = None):
        response = []
        for stream_name, last_id in streams.items():
            if stream_name not in self.streams:
                continue
            messages = self.streams[stream_name]
            try:
                last_seq = int(last_id.split("-")[0])
            except Exception:
                last_seq = 0
            
            new_msgs = []
            for msg_id, fields in messages:
                try:
                    msg_seq = int(msg_id.split("-")[0])
                except Exception:
                    msg_seq = 0
                if msg_seq > last_seq:
                    new_msgs.append((msg_id, fields))
            
            if new_msgs:
                if count:
                    new_msgs = new_msgs[:count]
                response.append((stream_name, new_msgs))
        
        if not response and block:
            await asyncio.sleep(min(block / 1000.0, 0.05))
            return []
        return response

    async def close(self):
        pass

@pytest.fixture(scope="session")
def event_loop():
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
    yield loop
    loop.close()

@pytest.fixture
def mock_redis() -> MockRedis:
    return MockRedis()

@pytest.fixture
async def client(mock_redis) -> AsyncClient:
    async def override_redis():
        return mock_redis

    app.dependency_overrides[get_redis] = override_redis
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
