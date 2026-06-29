"""Portfolio and Holdings schemas."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID
from pydantic import BaseModel, Field, field_validator


# ─── Holdings Schemas ─────────────────────────────────────────────────────────

class HoldingCreate(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=20, description="Stock or asset symbol")
    quantity: Decimal = Field(..., gt=0, description="Quantity of shares (must be positive)")
    avg_cost: Decimal = Field(..., gt=0, description="Average buy cost per share (must be positive)")

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, v: str) -> str:
        return v.strip().upper()


class HoldingResponse(BaseModel):
    id: UUID
    portfolio_id: UUID
    symbol: str
    quantity: Decimal
    avg_cost: Decimal
    added_at: datetime

    model_config = {"from_attributes": True}


# ─── Portfolio Schemas ────────────────────────────────────────────────────────

class PortfolioCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, description="Portfolio name")

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()


class PortfolioResponse(BaseModel):
    id: UUID
    user_id: UUID
    name: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PortfolioDetailResponse(PortfolioResponse):
    holdings: list[HoldingResponse] = []
