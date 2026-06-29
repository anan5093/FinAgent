import json
from typing import Dict, Any
from app.decomposer.query_decomposer import AgentTask

class QueueClient:
    async def publish_task(self, task: AgentTask, redis_client) -> str:
        """
        Publishes an AgentTask to the Redis Stream 'finagent:tasks'.
        """
        msg_fields = {
            "task_id": task.task_id,
            "agent_type": task.agent_type,
            "correlation_id": task.correlation_id,
            "payload": json.dumps(task.payload),
            "priority": str(task.priority),
            "timeout_seconds": str(task.timeout_seconds),
            "created_at": task.created_at
        }
        entry_id = await redis_client.xadd("finagent:tasks", msg_fields)
        return entry_id

    async def publish_result(self, result: Dict[str, Any], correlation_id: str, redis_client) -> None:
        """
        Publishes worker output to the Redis Stream 'finagent:results:{correlation_id}'.
        Sets an expiration of 5 minutes on the stream key to prevent memory leaks.
        """
        stream_name = f"finagent:results:{correlation_id}"
        # Convert dictionary values to strings/JSON for safe stream storage
        flat_result = {}
        for k, v in result.items():
            if isinstance(v, (dict, list)):
                flat_result[k] = json.dumps(v)
            else:
                flat_result[k] = str(v)
                
        await redis_client.xadd(stream_name, flat_result)
        await redis_client.expire(stream_name, 300)
