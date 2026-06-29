"""Audit logging service — write security and operations logs to database."""

from typing import Any
import json
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

logger = structlog.get_logger(__name__)


async def log_audit_event(
    db: AsyncSession,
    event_type: str,
    user_id: str | None = None,
    ip_address: str | None = None,
    resource: str | None = None,
    details: dict[str, Any] | None = None,
    trace_id: str | None = None,
) -> None:
    """Log an event to the append-only audit_log table.

    Runs within the current transaction (does not commit internally unless
    called in a separate session context, but here we run commit because
    audit logs must be persisted even if operations roll back, so we handle it).
    """
    try:
        # Cast details to JSON string for Postgres JSONB compatibility
        details_json = json.dumps(details) if details is not None else None

        query = text(
            "INSERT INTO audit_log (user_id, ip_address, event_type, resource, details, trace_id) "
            "VALUES (:user_id, :ip_address, :event_type, :resource, :details, :trace_id)"
        )

        params = {
            "user_id": user_id,
            "ip_address": ip_address,
            "event_type": event_type,
            "resource": resource,
            "details": details_json,
            "trace_id": trace_id,
        }

        await db.execute(query, params)
        await db.commit()

        logger.info(
            "audit_log_written",
            event_type=event_type,
            user_id=user_id,
            ip_address=ip_address,
            resource=resource,
        )
    except Exception as exc:
        logger.error(
            "audit_log_failed",
            error=str(exc),
            event_type=event_type,
            user_id=user_id,
        )
        # Try to rollback just in case, to prevent broken transactions
        try:
            await db.rollback()
        except Exception:
            pass


class AuditLogger:
    """Wrapper class for audit logging."""

    @staticmethod
    async def log(
        db: AsyncSession,
        event_type: str,
        user_id: str | None = None,
        ip_address: str | None = None,
        resource: str | None = None,
        details: dict[str, Any] | None = None,
        trace_id: str | None = None,
    ) -> None:
        """Log an event to the audit log."""
        await log_audit_event(
            db=db,
            event_type=event_type,
            user_id=user_id,
            ip_address=ip_address,
            resource=resource,
            details=details,
            trace_id=trace_id,
        )

