"""News router — proxies news feed requests to News MCP server."""

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
import httpx

from app.config import Settings
from app.dependencies import CurrentUser, SettingsDep, get_redis
from app.security import check_rate_limit

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.get(
    "/feed",
    summary="Get financial news feed",
    description="Validates rate limits and proxies request to News MCP server.",
)
async def get_news_feed(
    request: Request,
    settings: SettingsDep,
    current_user: CurrentUser,
    query: str | None = Query(None, description="Optional filter ticker or keyword"),
    limit: int = Query(10, ge=1, le=100, description="Max news articles to return"),
):
    """GET /api/v1/news/feed

    Proxies to News MCP server.
    """
    user_id = current_user.get("sub")
    ip_address = request.client.host if request.client else "unknown"

    # 1. Enforce Rate Limiting
    redis_client = await get_redis(request)
    rate_limit_res = await check_rate_limit(
        user_id=user_id,
        ip_address=ip_address,
        redis_client=redis_client,
        authenticated_limit=settings.rate_limit_authenticated_rpm,
        unauthenticated_limit=settings.rate_limit_unauthenticated_rpm,
    )
    if not rate_limit_res.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(rate_limit_res.retry_after_seconds)},
        )

    # 2. Forward request to upstream News MCP server
    # AGENT ASSUMPTION: Upstream News MCP exposes feed at /api/v1/news/feed
    upstream_url = f"{settings.news_mcp_url}/api/v1/news/feed"

    logger.info("proxying_news_feed", url=upstream_url, user_id=user_id, query=query, limit=limit)

    async with httpx.AsyncClient() as client:
        try:
            params = {"limit": limit}
            if query:
                params["query"] = query

            response = await client.get(
                upstream_url,
                params=params,
                headers={"X-User-Id": user_id},
                timeout=10.0,
            )

            if response.status_code != 200:
                logger.error(
                    "news_mcp_failed_response",
                    status_code=response.status_code,
                    body=response.text[:200],
                )
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Upstream News MCP service returned an error.",
                )

            return response.json()

        except httpx.RequestError as exc:
            logger.error("news_mcp_connection_failed", error=str(exc))
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Could not connect to News MCP service.",
            )
