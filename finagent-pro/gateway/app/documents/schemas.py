"""Document schemas."""

from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field


class DocumentResponse(BaseModel):
    id: UUID
    user_id: UUID
    filename: str
    document_type: str | None = None
    company_symbol: str | None = None
    page_count: int | None = None
    file_size_bytes: int | None = None
    status: str
    error_message: str | None = None
    uploaded_at: datetime

    model_config = {"from_attributes": True}


class UploadDocumentResponse(BaseModel):
    document: DocumentResponse
    message: str = "Document uploaded successfully and ingestion initiated."
