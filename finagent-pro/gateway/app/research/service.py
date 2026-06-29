"""Research service — forwards requests and streams SSE from Orchestrator."""

from __future__ import annotations

from typing import AsyncGenerator
import httpx
import structlog

logger = structlog.get_logger(__name__)


class ResearchService:
    """Service to proxy research queries to the Orchestrator."""

    @staticmethod
    async def stream_query(
        query: str,
        user_id: str,
        user_email: str,
        orchestrator_url: str,
    ) -> AsyncGenerator[str, None]:
        """Stream research agent logs and steps from the Orchestrator service.

        AGENT ASSUMPTION: Upstream orchestrator handles SSE streaming at
        /api/v1/research/query (matching the route pattern of the gateway).
        """
        upstream_url = f"{orchestrator_url}/api/v1/research/query"
        headers = {
            "X-User-Id": user_id,
            "X-User-Email": user_email,
        }

        logger.info(
            "proxying_research_query",
            upstream_url=upstream_url,
            user_id=user_id,
            query_preview=query[:50],
        )

        try:
            # We configure a 45-second timeout on the upstream connection
            timeout = httpx.Timeout(45.0, connect=10.0, read=45.0)
            async with httpx.AsyncClient(timeout=timeout) as client:
                async with client.stream(
                    "GET",
                    upstream_url,
                    params={"query": query},
                    headers=headers,
                ) as response:
                    if response.status_code != 200:
                        logger.error(
                            "orchestrator_failed_response",
                            status_code=response.status_code,
                            user_id=user_id,
                        )
                        yield f"event: error\ndata: Upstream Orchestrator returned status {response.status_code}\n\n"
                        return

                    async for line in response.aiter_lines():
                        # We yield each line back to the client
                        yield f"{line}\n"

        except httpx.RequestError as exc:
            logger.error(
                "orchestrator_connection_error",
                error=str(exc),
                user_id=user_id,
            )
            yield f"event: error\ndata: Connection to Orchestrator failed\n\n"
