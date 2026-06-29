from enum import Enum
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

class IntentType(str, Enum):
    equity_analysis = "equity_analysis"
    comparison = "comparison"
    portfolio_review = "portfolio_review"
    sector_analysis = "sector_analysis"
    risk_query = "risk_query"
    document_qa = "document_qa"
    market_overview = "market_overview"
    trade_setup = "trade_setup"

class Entities(BaseModel):
    symbols: List[str] = Field(default_factory=list)
    sectors: List[str] = Field(default_factory=list)
    document_ref: Optional[str] = None

class ClassificationResult(BaseModel):
    intent: IntentType
    entities: Entities
    confidence: float
    raw_query: str
