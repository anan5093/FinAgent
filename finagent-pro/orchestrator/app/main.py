from fastapi import FastAPI
from app.router import router

app = FastAPI(
    title="FinAgent Pro — Research Orchestrator",
    description="The brain service coordinating query intent classification, agent dispatching, result collecting, and report synthesis.",
    version="0.1.0"
)

app.include_router(router)
