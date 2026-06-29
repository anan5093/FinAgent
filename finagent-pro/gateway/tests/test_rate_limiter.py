"""Rate limiter unit tests."""

from unittest.mock import AsyncMock
import pytest
from app.security.rate_limiter import check_rate_limit, RateLimitResult


@pytest.mark.asyncio
async def test_rate_limiter_allowed(mock_redis):
    """Test rate limiter allowing requests when count is under limit."""
    res = await check_rate_limit(
        user_id="user-123",
        ip_address="127.0.0.1",
        redis_client=mock_redis,
        authenticated_limit=10,
    )
    assert res.allowed is True
    assert res.retry_after_seconds == 0


@pytest.mark.asyncio
async def test_rate_limiter_blocked():
    """Test rate limiter blocking requests when count exceeds limit."""
    # Create mock Redis returning card = 100 (breached limit of 5)
    class MockBlockedRedisPipeline:
        async def execute(self):
            return (0, 0, 100, True)  # zremrange, zadd, zcard (100), expire
        
        def zremrangebyscore(self, *args, **kwargs): return self
        def zadd(self, *args, **kwargs): return self
        def zcard(self, *args, **kwargs): return self
        def expire(self, *args, **kwargs): return self

    class MockBlockedRedis:
        def pipeline(self):
            return MockBlockedRedisPipeline()
            
        async def zrange(self, *args, **kwargs):
            import time
            # Oldest request in the set was 40 seconds ago
            return [(b"dummy", time.time() - 40)]

    blocked_redis = MockBlockedRedis()

    res = await check_rate_limit(
        user_id="user-123",
        ip_address="127.0.0.1",
        redis_client=blocked_redis,
        authenticated_limit=5,
    )
    assert res.allowed is False
    # Oldest is now - 40, so retry after = oldest_score + 60 - now = -40 + 60 = 20 seconds
    assert 18 <= res.retry_after_seconds <= 22


@pytest.mark.asyncio
async def test_rate_limiter_fail_open():
    """Test rate limiter fails open if Redis throws exceptions."""
    failing_redis = AsyncMock()
    failing_redis.pipeline.side_effect = Exception("Redis connection refused")

    res = await check_rate_limit(
        user_id="user-123",
        ip_address="127.0.0.1",
        redis_client=failing_redis,
        authenticated_limit=10,
    )
    # Failure in rate limiter should fail open, allowing request
    assert res.allowed is True
