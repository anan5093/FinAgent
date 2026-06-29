"""Research module Pydantic schemas."""

from pydantic import BaseModel, Field


class ResearchQueryResponse(BaseModel):
    """Schema for direct JSON responses from the research module (if any)."""
    task_id: str = Field(..., description="Unique ID for the spawned research agent task")
    status: str = Field(..., description="Current status of the research query")
