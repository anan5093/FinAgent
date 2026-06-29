"""Document management database service."""

from __future__ import annotations

from typing import Any
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

logger = structlog.get_logger(__name__)


class DocumentService:
    """Service to handle Document metadata stored in PostgreSQL."""

    @staticmethod
    async def get_documents(user_id: str, db: AsyncSession) -> list[dict[str, Any]]:
        """Retrieve list of documents uploaded by the user."""
        query = text(
            "SELECT id, user_id, filename, document_type, company_symbol, page_count, "
            "file_size_bytes, status, error_message, uploaded_at "
            "FROM documents WHERE user_id = :user_id ORDER BY uploaded_at DESC"
        )
        result = await db.execute(query, {"user_id": user_id})
        return [dict(row) for row in result.mappings()]

    @staticmethod
    async def get_document(doc_id: str, user_id: str, db: AsyncSession) -> dict[str, Any] | None:
        """Fetch a specific document metadata, verifying user ownership."""
        query = text(
            "SELECT id, user_id, filename, document_type, company_symbol, page_count, "
            "file_size_bytes, status, error_message, uploaded_at "
            "FROM documents WHERE id = :doc_id AND user_id = :user_id"
        )
        result = await db.execute(query, {"doc_id": doc_id, "user_id": user_id})
        row = result.mappings().first()
        return dict(row) if row else None

    @staticmethod
    async def create_document(
        user_id: str,
        filename: str,
        document_type: str,
        company_symbol: str | None,
        file_size_bytes: int,
        db: AsyncSession,
    ) -> dict[str, Any]:
        """Insert a new document record in the 'processing' state."""
        query = text(
            "INSERT INTO documents (user_id, filename, document_type, company_symbol, file_size_bytes, status) "
            "VALUES (:user_id, :filename, :document_type, :company_symbol, :file_size_bytes, 'processing') "
            "RETURNING id, user_id, filename, document_type, company_symbol, page_count, file_size_bytes, status, error_message, uploaded_at"
        )
        result = await db.execute(
            query,
            {
                "user_id": user_id,
                "filename": filename,
                "document_type": document_type,
                "company_symbol": company_symbol,
                "file_size_bytes": file_size_bytes,
            },
        )
        await db.commit()
        row = result.mappings().first()
        return dict(row)

    @staticmethod
    async def update_document_status(
        doc_id: str,
        status: str,
        error_message: str | None,
        db: AsyncSession,
    ) -> None:
        """Update the status/error message of a document (e.g. from RAG callbacks)."""
        query = text(
            "UPDATE documents SET status = :status, error_message = :error_message "
            "WHERE id = :doc_id"
        )
        await db.execute(query, {"status": status, "error_message": error_message, "doc_id": doc_id})
        await db.commit()
        logger.info("document_status_updated", doc_id=doc_id, status=status)
