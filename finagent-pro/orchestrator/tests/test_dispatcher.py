import pytest
import asyncio
import json
from datetime import datetime
from app.decomposer.query_decomposer import AgentTask
from app.dispatcher.queue_client import QueueClient
from app.dispatcher.result_collector import ResultCollector

@pytest.mark.asyncio
async def test_queue_client_publish_task(mock_redis):
    client = QueueClient()
    task = AgentTask(
        task_id="task-123",
        correlation_id="corr-456",
        agent_type="news",
        payload={"symbol": "AAPL", "days": 30},
        priority=2,
        timeout_seconds=15,
        created_at="2026-06-11T12:00:00"
    )
    
    entry_id = await client.publish_task(task, mock_redis)
    assert entry_id == "1-0"
    
    # Check that it exists in the stream
    stream_msgs = mock_redis.streams.get("finagent:tasks")
    assert stream_msgs is not None
    assert len(stream_msgs) == 1
    
    msg_id, fields = stream_msgs[0]
    assert msg_id == "1-0"
    assert fields["task_id"] == "task-123"
    assert fields["agent_type"] == "news"
    assert fields["correlation_id"] == "corr-456"
    assert json.loads(fields["payload"]) == {"symbol": "AAPL", "days": 30}
    assert fields["priority"] == "2"

@pytest.mark.asyncio
async def test_queue_client_publish_result(mock_redis):
    client = QueueClient()
    result_data = {
        "agent_type": "technical",
        "status": "success",
        "data": {"trend": "Bullish", "rsi": 65},
        "error": None
    }
    
    await client.publish_result(result_data, "corr-456", mock_redis)
    
    stream_name = "finagent:results:corr-456"
    assert stream_name in mock_redis.streams
    assert mock_redis.expired_keys.get(stream_name) == 300
    
    msg_id, fields = mock_redis.streams[stream_name][0]
    assert fields["agent_type"] == "technical"
    assert fields["status"] == "success"
    assert json.loads(fields["data"]) == {"trend": "Bullish", "rsi": 65}
    assert fields["error"] == "None"

@pytest.mark.asyncio
async def test_result_collector_collect_success(mock_redis):
    collector = ResultCollector()
    correlation_id = "corr-success"
    stream_name = f"finagent:results:{correlation_id}"
    
    # Pre-populate mock redis stream with agent results
    await mock_redis.xadd(stream_name, {
        "agent_type": "news",
        "status": "success",
        "data": json.dumps({"sentiment": "Positive"}),
        "error": ""
    })
    await mock_redis.xadd(stream_name, {
        "agent_type": "technical",
        "status": "success",
        "data": json.dumps({"trend": "Bullish"}),
        "error": ""
    })
    
    expected_agents = ["news", "technical"]
    aggregated = await collector.collect(correlation_id, expected_agents, mock_redis, timeout_seconds=1)
    
    assert aggregated["success_count"] == 2
    assert aggregated["failure_count"] == 0
    assert aggregated["results"]["news"]["data"] == {"sentiment": "Positive"}
    assert aggregated["results"]["technical"]["data"] == {"trend": "Bullish"}

@pytest.mark.asyncio
async def test_result_collector_collect_timeout(mock_redis):
    collector = ResultCollector()
    correlation_id = "corr-timeout"
    stream_name = f"finagent:results:{correlation_id}"
    
    # Pre-populate only one agent result (fundamental)
    await mock_redis.xadd(stream_name, {
        "agent_type": "fundamental",
        "status": "success",
        "data": json.dumps({"pe": 25.5}),
        "error": ""
    })
    
    expected_agents = ["fundamental", "risk"]
    # Run with a short timeout to prevent blocking during tests
    aggregated = await collector.collect(correlation_id, expected_agents, mock_redis, timeout_seconds=0.2)
    
    assert aggregated["success_count"] == 1
    assert aggregated["failure_count"] == 1
    assert aggregated["results"]["fundamental"]["status"] == "success"
    assert aggregated["results"]["risk"]["status"] == "timeout"
    assert "timeout" in aggregated["results"]["risk"]["error"].lower()

@pytest.mark.asyncio
async def test_result_collector_collect_stream(mock_redis):
    collector = ResultCollector()
    correlation_id = "corr-stream"
    stream_name = f"finagent:results:{correlation_id}"
    
    # Pre-populate fundamental (success) and news (failed)
    await mock_redis.xadd(stream_name, {
        "agent_type": "fundamental",
        "status": "success",
        "data": json.dumps({"pe": 25.5}),
        "error": ""
    })
    await mock_redis.xadd(stream_name, {
        "agent_type": "news",
        "status": "failed",
        "data": "",
        "error": "News API rate limited"
    })
    
    expected_agents = ["fundamental", "news"]
    events = []
    async for event_type, data in collector.collect_stream(correlation_id, expected_agents, mock_redis, timeout_seconds=0.2):
        events.append((event_type, data))
        
    # Should yield progress events and final aggregated block
    agent_completed_events = [e for e in events if e[0] == "agent_completed"]
    agent_failed_events = [e for e in events if e[0] == "agent_failed"]
    aggregated_events = [e for e in events if e[0] == "aggregated"]
    
    assert len(agent_completed_events) == 1
    assert agent_completed_events[0][1]["agent"] == "fundamental"
    assert agent_completed_events[0][1]["status"] == "success"
    
    assert len(agent_failed_events) == 1
    assert agent_failed_events[0][1]["agent"] == "news"
    assert agent_failed_events[0][1]["status"] == "failed"
    assert "rate limited" in agent_failed_events[0][1]["error"].lower()
    
    assert len(aggregated_events) == 1
    assert aggregated_events[0][1]["success_count"] == 1
    assert aggregated_events[0][1]["failure_count"] == 1
