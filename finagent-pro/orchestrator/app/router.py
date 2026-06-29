import uuid
import asyncio
import logging
import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from typing import Optional, List
from app.config import settings
from app.intent.classifier import IntentClassifier
from app.decomposer.query_decomposer import QueryDecomposer, AgentTask
from app.dispatcher.queue_client import QueueClient
from app.dispatcher.result_collector import ResultCollector
from app.synthesis.report_synthesizer import ReportSynthesizer
from app.streaming.sse_manager import SseManager
from pydantic import BaseModel

logger = logging.getLogger(__name__)
router = APIRouter()

class ResearchQueryRequest(BaseModel):
    query: str
    user_id: Optional[str] = None
    portfolio_id: Optional[str] = None

async def get_redis():
    client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    try:
        yield client
    finally:
        await client.close()

async def event_generator(req: ResearchQueryRequest, redis_client: aioredis.Redis):
    classifier = IntentClassifier()
    decomposer = QueryDecomposer()
    queue_client = QueueClient()
    collector = ResultCollector()
    synthesizer = ReportSynthesizer()
    
    correlation_id = str(uuid.uuid4())
    
    try:
        # 1. Classify intent
        result = await classifier.classify(req.query)
        
        # 2. Decompose query into parallel tasks
        tasks = decomposer.decompose(result, {"portfolio_id": req.portfolio_id})
        if tasks:
            correlation_id = tasks[0].correlation_id
            
        yield SseManager.format_event("query_received", {
            "correlation_id": correlation_id,
            "intent": result.intent.value,
            "entities": {
                "symbols": result.entities.symbols,
                "sectors": result.entities.sectors,
                "document_ref": result.entities.document_ref
            }
        })
        
        # 3. Bypass queue for Document QA
        if result.intent == "document_qa":
            yield SseManager.format_event("synthesis_started", {"message": "Reading document & generating Q&A report..."})
            mock_report = (
                f"# Document Q&A Report\n\n"
                f"**Query:** {req.query}\n\n"
                f"**Answer:** This is a simulated document Q&A response for your query. "
                f"The document contains audit context regarding regulatory compliance."
            )
            # Stream mock report
            chunk_size = 15
            for i in range(0, len(mock_report), chunk_size):
                yield SseManager.format_event("report_chunk", {"text": mock_report[i:i+chunk_size]})
                await asyncio.sleep(0.01)
            yield SseManager.format_event("done", {"total_latency_ms": 200, "agents_succeeded": 1, "agents_failed": 0})
            return
            
        # 4. Dispatch tasks
        if not tasks:
            yield SseManager.format_event("done", {"total_latency_ms": 0, "agents_succeeded": 0, "agents_failed": 0})
            return
            
        expected_agents = [t.agent_type for t in tasks]
        for t in tasks:
            await queue_client.publish_task(t, redis_client)
            
        yield SseManager.format_event("agents_dispatched", {
            "agents": expected_agents,
            "parallel": True
        })
        
        # 5. Collect stream outputs
        aggregated_result = None
        # Timeout set to 15s for development speed and responsiveness
        async for event_type, data in collector.collect_stream(correlation_id, expected_agents, redis_client, timeout_seconds=15):
            if event_type == "aggregated":
                aggregated_result = data
            else:
                yield SseManager.format_event(event_type, data)
                
        if not aggregated_result:
            yield SseManager.format_event("done", {"total_latency_ms": 15000, "agents_succeeded": 0, "agents_failed": len(expected_agents)})
            return
            
        # 6. Synthesize Report
        yield SseManager.format_event("synthesis_started", {"message": "Generating research report..."})
        
        async for chunk in synthesizer.synthesize(correlation_id, result.intent.value, aggregated_result):
            yield SseManager.format_event("report_chunk", {"text": chunk})
            
        yield SseManager.format_event("done", {
            "total_latency_ms": aggregated_result["total_latency_ms"],
            "agents_succeeded": aggregated_result["success_count"],
            "agents_failed": aggregated_result["failure_count"]
        })
        
    except Exception as e:
        logger.error(f"Error in orchestrator event stream: {e}", exc_info=True)
        yield SseManager.format_event("error", {"message": "Internal orchestration error occurred."})
        yield SseManager.format_event("done", {"total_latency_ms": 0, "agents_succeeded": 0, "agents_failed": 0})

@router.post("/research/query")
async def research_query(req: ResearchQueryRequest, redis_client: aioredis.Redis = Depends(get_redis)):
    return StreamingResponse(
        event_generator(req, redis_client),
        media_type="text/event-stream"
    )

@router.get("/health")
async def health():
    return {"status": "healthy"}
