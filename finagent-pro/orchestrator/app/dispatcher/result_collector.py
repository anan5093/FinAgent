import json
import asyncio
import time
import logging
from typing import List, Dict, Any, AsyncIterator, Tuple

logger = logging.getLogger(__name__)

class ResultCollector:
    async def collect(self, correlation_id: str, expected_agents: List[str], redis_client, timeout_seconds: int = 45) -> Dict[str, Any]:
        """
        Polls the Redis stream 'finagent:results:{correlation_id}' for incoming agent responses.
        Exits when all expected agents return success/error OR when the timeout limit is reached.
        """
        stream_name = f"finagent:results:{correlation_id}"
        results = {}
        expected_set = set(expected_agents)
        
        start_time = time.time()
        last_id = "0-0"
        
        while True:
            elapsed = time.time() - start_time
            if elapsed >= timeout_seconds:
                logger.warning(f"Timeout reached while collecting results for {correlation_id}.")
                break
                
            if expected_set and set(results.keys()) >= expected_set:
                break
                
            try:
                response = await redis_client.xread(
                    streams={stream_name: last_id},
                    count=10,
                    block=1000
                )
                
                if response:
                    for stream, messages in response:
                        for msg_id, fields in messages:
                            agent_type = fields.get("agent_type")
                            status = fields.get("status", "success")
                            
                            # Deserialize payload
                            data_raw = fields.get("data")
                            data = None
                            if data_raw:
                                try:
                                    data = json.loads(data_raw)
                                except Exception:
                                    data = data_raw
                                    
                            error = fields.get("error")
                            
                            if agent_type:
                                results[agent_type] = {
                                    "agent_type": agent_type,
                                    "status": status,
                                    "data": data,
                                    "error": error
                                }
                            last_id = msg_id
            except Exception as e:
                logger.error(f"Error reading result stream {stream_name}: {e}")
                await asyncio.sleep(0.5)
                
            await asyncio.sleep(0.1)
            
        latency_ms = int((time.time() - start_time) * 1000)
        success_count = 0
        failure_count = 0
        
        for agent in expected_agents:
            if agent not in results:
                results[agent] = {
                    "agent_type": agent,
                    "status": "timeout",
                    "data": None,
                    "error": "Agent did not respond within timeout limit"
                }
                failure_count += 1
            else:
                if results[agent]["status"] == "success":
                    success_count += 1
                else:
                    failure_count += 1
                    
        return {
            "correlation_id": correlation_id,
            "results": results,
            "success_count": success_count,
            "failure_count": failure_count,
            "total_latency_ms": latency_ms
        }

    async def collect_stream(self, correlation_id: str, expected_agents: List[str], redis_client, timeout_seconds: int = 15) -> AsyncIterator[Tuple[str, Dict[str, Any]]]:
        """
        Polls the Redis stream and yields progress events as they arrive (agent_completed, agent_failed).
        Finally, yields the final aggregated results block.
        """
        stream_name = f"finagent:results:{correlation_id}"
        results = {}
        expected_set = set(expected_agents)
        start_time = time.time()
        last_id = "0-0"
        
        while True:
            elapsed = time.time() - start_time
            if elapsed >= timeout_seconds:
                break
                
            if expected_set and set(results.keys()) >= expected_set:
                break
                
            try:
                response = await redis_client.xread(
                    streams={stream_name: last_id},
                    count=10,
                    block=1000
                )
                
                if response:
                    for stream, messages in response:
                        for msg_id, fields in messages:
                            agent_type = fields.get("agent_type")
                            status = fields.get("status", "success")
                            
                            data_raw = fields.get("data")
                            data = None
                            if data_raw:
                                try:
                                    data = json.loads(data_raw)
                                except Exception:
                                    data = data_raw
                                    
                            error = fields.get("error")
                            
                            if agent_type and agent_type not in results:
                                results[agent_type] = {
                                    "agent_type": agent_type,
                                    "status": status,
                                    "data": data,
                                    "error": error
                                }
                                elapsed_ms = int((time.time() - start_time) * 1000)
                                if status == "success":
                                    yield "agent_completed", {"agent": agent_type, "status": "success", "latency_ms": elapsed_ms}
                                else:
                                    yield "agent_failed", {"agent": agent_type, "status": status, "error": error}
                            last_id = msg_id
            except Exception as e:
                logger.error(f"Error reading result stream {stream_name}: {e}")
                await asyncio.sleep(0.5)
                
            await asyncio.sleep(0.1)
            
        # Check for timeouts
        success_count = 0
        failure_count = 0
        for agent in expected_agents:
            if agent not in results:
                results[agent] = {
                    "agent_type": agent,
                    "status": "timeout",
                    "data": None,
                    "error": "Agent did not respond within timeout"
                }
                yield "agent_failed", {"agent": agent, "status": "timeout", "error": "Agent did not respond within timeout"}
                failure_count += 1
            else:
                if results[agent]["status"] == "success":
                    success_count += 1
                else:
                    failure_count += 1
                    
        latency_ms = int((time.time() - start_time) * 1000)
        yield "aggregated", {
            "correlation_id": correlation_id,
            "results": results,
            "success_count": success_count,
            "failure_count": failure_count,
            "total_latency_ms": latency_ms
        }
