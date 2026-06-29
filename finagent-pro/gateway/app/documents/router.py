"""Documents router — handles file upload, listings, and status checks."""

import structlog
from uuid import UUID
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.dependencies import CurrentUser, DbSession, SettingsDep
from app.documents.schemas import DocumentResponse, UploadDocumentResponse
from app.documents.service import DocumentService

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.post(
    "/upload",
    response_model=UploadDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload financial documents for ingestion",
)
async def upload_document(
    current_user: CurrentUser,
    settings: SettingsDep,
    db: DbSession,
    file: UploadFile = File(...),
    document_type: str = Form(
        "other",
        description="Type of document (e.g. annual_report, earnings_transcript)",
    ),
    company_symbol: str | None = Form(
        None,
        description="Optional stock ticker associated with the document",
    ),
):
    """POST /api/v1/documents/upload

    Accepts file uploads (PDF/TXT), validates size/type, inserts status metadata,
    and forwards the document to downstream rag-service.
    """
    user_id = current_user.get("sub")

    # 1. Validate MIME Type
    if file.content_type not in settings.allowed_document_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Invalid file type '{file.content_type}'. "
                f"Allowed types: {settings.allowed_document_types}"
            ),
        )

    # 2. Validate Document Type Check Constraint
    allowed_types = {"annual_report", "earnings_transcript", "sebi_filing", "research_report", "other"}
    if document_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid document type. Allowed types: {list(allowed_types)}",
        )

    # 3. Read content to validate file size
    content = await file.read()
    file_size = len(content)

    if file_size > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"File size ({file_size} bytes) exceeds the maximum allowed size of "
                f"{settings.max_upload_size_bytes} bytes."
            ),
        )

    # Normalize symbol
    symbol = company_symbol.strip().upper() if company_symbol else None

    # 4. Save metadata to DB as 'processing'
    db_doc = await DocumentService.create_document(
        user_id=user_id,
        filename=file.filename or "unknown",
        document_type=document_type,
        company_symbol=symbol,
        file_size_bytes=file_size,
        db=db,
    )

    # 5. Forward file to downstream RAG service
    async with httpx.AsyncClient() as client:
        try:
            # Reconstruct request for downstream service
            files = {"file": (file.filename, content, file.content_type)}
            data = {
                "document_id": str(db_doc["id"]),
                "document_type": document_type,
                "company_symbol": symbol or "",
            }
            # Downstream ingestion endpoint path
            upstream_url = f"{settings.rag_service_url}/api/v1/documents/ingest"

            logger.info("forwarding_to_rag_service", url=upstream_url, doc_id=str(db_doc["id"]))

            response = await client.post(
                upstream_url,
                files=files,
                data=data,
                headers={"X-User-Id": user_id},
                timeout=30.0,
            )

            if response.status_code != 200:
                raise httpx.HTTPStatusError(
                    f"Downstream RAG returned status {response.status_code}",
                    request=None,
                    response=response,
                )

        except Exception as exc:
            logger.error("rag_service_ingest_failed", error=str(exc), doc_id=str(db_doc["id"]))
            # Mark document as failed in DB since ingestion start failed
            await DocumentService.update_document_status(
                doc_id=str(db_doc["id"]),
                status="failed",
                error_message=f"Failed to initiate ingestion: {str(exc)}",
                db=db,
            )
            # Re-fetch status so returning response is correct
            db_doc["status"] = "failed"
            db_doc["error_message"] = f"Failed to initiate ingestion: {str(exc)}"
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Document upload succeeded but downstream ingestion failed to initiate.",
            )

    return {"document": db_doc, "message": "Document uploaded successfully and ingestion initiated."}


@router.get(
    "",
    response_model=list[DocumentResponse],
    summary="List all uploaded documents",
)
async def list_documents(
    current_user: CurrentUser,
    db: DbSession,
):
    """Retrieve metadata and status for all documents uploaded by the authenticated user."""
    user_id = current_user.get("sub")
    return await DocumentService.get_documents(user_id=user_id, db=db)


@router.get(
    "/{doc_id}",
    response_model=DocumentResponse,
    summary="Get document ingestion status",
)
async def get_document_status(
    doc_id: UUID,
    current_user: CurrentUser,
    db: DbSession,
):
    """Retrieve metadata and ingestion status for a specific document."""
    user_id = current_user.get("sub")
    doc = await DocumentService.get_document(doc_id=str(doc_id), user_id=user_id, db=db)
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )
    return doc
