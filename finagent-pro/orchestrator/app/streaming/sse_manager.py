import json
from typing import Dict, Any

class SseManager:
    @staticmethod
    def format_event(event: str, data: Dict[str, Any]) -> str:
        """
        Formats data into a standard Server-Sent Event (SSE) block.
        Format:
          event: event_name
          data: {"json": "payload"}
        """
        json_data = json.dumps(data)
        return f"event: {event}\ndata: {json_data}\n\n"
