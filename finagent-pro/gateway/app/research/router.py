"""Research router — exposes SSE research endpoint proxying to Orchestrator."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse

from app.config import Settings
from app.dependencies import CurrentUser, DbSession, SettingsDep, get_redis
from app.research.service import ResearchService
from app.security import check_rate_limit, is_prompt_injection, log_audit_event

router = APIRouter()


@router.get(
    "/query",
    summary="Stream research query steps via SSE",
    description="Validates rate limits and injection filters, then streams logs from the orchestrator.",
)
async def research_query(
    request: Request,
    settings: SettingsDep,
    current_user: CurrentUser,
    db: DbSession,
    query: str = Query(..., min_length=1, description="Research query/prompt"),
):
    """GET /api/v1/research/query

    SSE streaming endpoint that proxies to the Orchestrator.
    """
    user_id = current_user.get("sub")
    user_email = current_user.get("email")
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

    # 2. Check for Prompt Injection
    injection_res = await is_prompt_injection(query, settings)
    if injection_res.blocked:
        # Asynchronously log audit event for prompt injection attempt
        await log_audit_event(
            db=db,
            event_type="PROMPT_INJECTION_ATTEMPT",
            user_id=user_id,
            ip_address=ip_address,
            resource="/api/v1/research/query",
            details={"query": query[:200], "layer": injection_res.layer},
        )
        # Rule: Return generic HTTP 400 error. Do NOT reveal injection detection reason.
        from fastapi.responses import JSONResponse
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Query could not be processed.", "code": "INVALID_QUERY"},
        )

    # 3. Stream from upstream Orchestrator service
    return StreamingResponse(
        ResearchService.stream_query(
            query=query,
            user_id=user_id,
            user_email=user_email,
            orchestrator_url=settings.orchestrator_url,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable buffering in Nginx if any
        },
    )
