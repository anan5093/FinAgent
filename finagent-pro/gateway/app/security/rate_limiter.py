"""Redis sliding window rate limiter."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
import structlog
from redis.asyncio import Redis

logger = structlog.get_logger(__name__)


@dataclass
class RateLimitResult:
    allowed: bool
    retry_after_seconds: int = 0


async def check_rate_limit(
    user_id: str | None,
    ip_address: str,
    redis_client: Redis,
    authenticated_limit: int = 100,  # requests per minute
    unauthenticated_limit: int = 10,   # requests per minute
) -> RateLimitResult:
    """Implement a Redis sliding window rate limiter using a sorted set.

    Key pattern: ratelimit:{identifier}
    Score: Unix timestamp (seconds)
    Value: unique identifier (timestamp + uuid) to avoid collisions
    """
    identifier = user_id if user_id is not None else ip_address
    limit = authenticated_limit if user_id is not None else unauthenticated_limit
    key = f"ratelimit:{identifier}"

    now = time.time()
    window_start = now - 60
    member = f"{now}-{uuid.uuid4()}"

    try:
        # We run as a pipeline to minimize round-trips
        pipe = redis_client.pipeline()
        pipe.zremrangebyscore(key, "-inf", window_start)
        pipe.zadd(key, {member: now})
        pipe.zcard(key)
        pipe.expire(key, 60)
        
        # Execute pipeline
        _, _, count, _ = await pipe.execute()

        if count > limit:
            # Fetch the oldest element in the window to compute retry after
            oldest = await redis_client.zrange(key, 0, 0, withscores=True)
            if oldest:
                oldest_score = oldest[0][1]
                retry_after = int(oldest_score + 60 - now)
                retry_after_seconds = max(1, retry_after)
            else:
                retry_after_seconds = 1

            logger.warning(
                "rate_limit_exceeded",
                identifier=identifier,
                limit=limit,
                count=count,
                retry_after_seconds=retry_after_seconds,
            )
            return RateLimitResult(allowed=False, retry_after_seconds=retry_after_seconds)

        return RateLimitResult(allowed=True)

    except Exception as exc:
        # Fail open: if Redis is down, we don't want to block traffic, but we log the error
        logger.error("rate_limiter_failed", error=str(exc), identifier=identifier)
        return RateLimitResult(allowed=True)
