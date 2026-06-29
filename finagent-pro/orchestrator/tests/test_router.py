import pytest
import json
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "healthy"}

@pytest.mark.asyncio
async def test_research_query_document_qa(client: AsyncClient):
    req_body = {
        "query": "Read audit report document and give summary",
        "user_id": "user-123",
        "portfolio_id": "port-456"
    }
    
    async with client.stream("POST", "/research/query", json=req_body) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers.get("content-type", "")
        
        events = []
        async for line in response.aiter_lines():
            if line.strip():
                events.append(line)
        
        # Ensure proper SSE formatting was received
        assert len(events) > 0
        has_query_received = False
        has_synthesis_started = False
        has_report_chunk = False
        has_done = False
        
        for ev in events:
            if ev.startswith("event: query_received"):
                has_query_received = True
            elif ev.startswith("event: synthesis_started"):
                has_synthesis_started = True
            elif ev.startswith("event: report_chunk"):
                has_report_chunk = True
            elif ev.startswith("event: done"):
                has_done = True
                
        assert has_query_received
        assert has_synthesis_started
        assert has_report_chunk
        assert has_done

@pytest.mark.asyncio
async def test_research_query_normal_flow_timeout(client: AsyncClient, mock_redis):
    # This query will resolve as equity_analysis and generate news, technical, fundamental, risk tasks.
    # Since no background workers exist, it will time out after 15s.
    # To avoid long test runs, we can patch the result collector timeout to 0.1s in router.py
    # But since it's passed as timeout_seconds=15 in router.py, we can patch that parameter or let it timeout.
    # Let's mock ResultCollector.collect_stream to instantly return empty or dummy aggregated results.
    from unittest.mock import patch, MagicMock
    
    mock_collect_stream = MagicMock()
    async def dummy_generator(*args, **kwargs):
        # Yield agent completion and then aggregated results block
        yield "agent_completed", {"agent": "news", "status": "success", "latency_ms": 10}
        yield "aggregated", {
            "correlation_id": "mock-corr-id",
            "results": {
                "news": {
                    "agent_type": "news",
                    "status": "success",
                    "data": {"sentiment": "Positive", "summary": "Good news"},
                    "error": None
                }
            },
            "success_count": 1,
            "failure_count": 0,
            "total_latency_ms": 10
        }
        
    mock_collect_stream.side_effect = dummy_generator
    
    req_body = {
        "query": "Analyze INFY.NS stock",
        "user_id": "user-123",
        "portfolio_id": "port-456"
    }
    
    with patch("app.router.ResultCollector.collect_stream", mock_collect_stream):
        async with client.stream("POST", "/research/query", json=req_body) as response:
            assert response.status_code == 200
            
            events = []
            async for line in response.aiter_lines():
                if line.strip():
                    events.append(line)
                    
            assert any(ev.startswith("event: query_received") for ev in events)
            assert any(ev.startswith("event: agents_dispatched") for ev in events)
            assert any(ev.startswith("event: agent_completed") for ev in events)
            assert any(ev.startswith("event: synthesis_started") for ev in events)
            assert any(ev.startswith("event: report_chunk") for ev in events)
            assert any(ev.startswith("event: done") for ev in events)
            
            # Check tasks published to mock redis
            stream_msgs = mock_redis.streams.get("finagent:tasks")
            assert stream_msgs is not None
            assert len(stream_msgs) > 0
            agent_types = {m[1]["agent_type"] for m in stream_msgs}
            assert "news" in agent_types
            assert "technical" in agent_types
