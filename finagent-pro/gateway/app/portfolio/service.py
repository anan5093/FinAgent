"""Portfolio database service."""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

logger = structlog.get_logger(__name__)


class PortfolioService:
    """Service to handle Portfolio and Holding database transactions."""

    # ─── Portfolio Operations ──────────────────────────────────────────────────

    @staticmethod
    async def get_portfolios(user_id: str, db: AsyncSession) -> list[dict[str, Any]]:
        """List all portfolios belonging to a user."""
        query = text(
            "SELECT id, user_id, name, created_at, updated_at "
            "FROM portfolios WHERE user_id = :user_id ORDER BY name"
        )
        result = await db.execute(query, {"user_id": user_id})
        return [dict(row) for row in result.mappings()]

    @staticmethod
    async def get_portfolio(portfolio_id: str, user_id: str, db: AsyncSession) -> dict[str, Any] | None:
        """Fetch a specific portfolio by ID, validating it belongs to the user."""
        query = text(
            "SELECT id, user_id, name, created_at, updated_at "
            "FROM portfolios WHERE id = :portfolio_id AND user_id = :user_id"
        )
        result = await db.execute(query, {"portfolio_id": portfolio_id, "user_id": user_id})
        row = result.mappings().first()
        return dict(row) if row else None

    @staticmethod
    async def create_portfolio(user_id: str, name: str, db: AsyncSession) -> dict[str, Any]:
        """Create a new portfolio."""
        query = text(
            "INSERT INTO portfolios (user_id, name) "
            "VALUES (:user_id, :name) "
            "RETURNING id, user_id, name, created_at, updated_at"
        )
        result = await db.execute(query, {"user_id": user_id, "name": name})
        await db.commit()
        row = result.mappings().first()
        return dict(row)

    @staticmethod
    async def update_portfolio(
        portfolio_id: str, user_id: str, name: str, db: AsyncSession
    ) -> dict[str, Any] | None:
        """Update a portfolio name."""
        query = text(
            "UPDATE portfolios SET name = :name, updated_at = NOW() "
            "WHERE id = :portfolio_id AND user_id = :user_id "
            "RETURNING id, user_id, name, created_at, updated_at"
        )
        result = await db.execute(query, {"portfolio_id": portfolio_id, "user_id": user_id, "name": name})
        await db.commit()
        row = result.mappings().first()
        return dict(row) if row else None

    @staticmethod
    async def delete_portfolio(portfolio_id: str, user_id: str, db: AsyncSession) -> bool:
        """Delete a portfolio (cascade deletes holdings automatically)."""
        query = text(
            "DELETE FROM portfolios WHERE id = :portfolio_id AND user_id = :user_id"
        )
        result = await db.execute(query, {"portfolio_id": portfolio_id, "user_id": user_id})
        await db.commit()
        return result.rowcount > 0

    # ─── Holding Operations ───────────────────────────────────────────────────

    @staticmethod
    async def get_holdings(portfolio_id: str, db: AsyncSession) -> list[dict[str, Any]]:
        """List all holdings in a portfolio."""
        query = text(
            "SELECT id, portfolio_id, symbol, quantity, avg_cost, added_at "
            "FROM holdings WHERE portfolio_id = :portfolio_id ORDER BY symbol"
        )
        result = await db.execute(query, {"portfolio_id": portfolio_id})
        return [dict(row) for row in result.mappings()]

    @staticmethod
    async def add_holding(
        portfolio_id: str, symbol: str, quantity: Decimal, avg_cost: Decimal, db: AsyncSession
    ) -> dict[str, Any]:
        """Add a holding to a portfolio."""
        query = text(
            "INSERT INTO holdings (portfolio_id, symbol, quantity, avg_cost) "
            "VALUES (:portfolio_id, :symbol, :quantity, :avg_cost) "
            "RETURNING id, portfolio_id, symbol, quantity, avg_cost, added_at"
        )
        result = await db.execute(
            query,
            {
                "portfolio_id": portfolio_id,
                "symbol": symbol,
                "quantity": quantity,
                "avg_cost": avg_cost,
            },
        )
        await db.commit()
        row = result.mappings().first()
        return dict(row)

    @staticmethod
    async def remove_holding(holding_id: str, portfolio_id: str, db: AsyncSession) -> bool:
        """Remove a holding from a portfolio."""
        query = text(
            "DELETE FROM holdings WHERE id = :holding_id AND portfolio_id = :portfolio_id"
        )
        result = await db.execute(query, {"holding_id": holding_id, "portfolio_id": portfolio_id})
        await db.commit()
        return result.rowcount > 0
