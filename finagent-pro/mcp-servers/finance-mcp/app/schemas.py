from pydantic import BaseModel, Field
from typing import List, Optional

class FinancialsRequest(BaseModel):
    symbol: str = Field(..., description="Stock symbol (e.g. INFY.NS, RELIANCE.NS, AAPL)")
    periods: int = Field(4, description="Number of historical periods (quarters/years) to retrieve")

class IncomeStatementPeriod(BaseModel):
    period: str
    revenue: Optional[float] = None
    net_profit: Optional[float] = None
    eps: Optional[float] = None
    ebitda: Optional[float] = None

class BalanceSheetPeriod(BaseModel):
    period: str
    total_assets: Optional[float] = None
    total_debt: Optional[float] = None
    equity: Optional[float] = None
    cash: Optional[float] = None

class CashFlowPeriod(BaseModel):
    period: str
    operating_cash_flow: Optional[float] = None
    free_cash_flow: Optional[float] = None
    capex: Optional[float] = None

class FinancialsResponse(BaseModel):
    symbol: str
    income_statement: List[IncomeStatementPeriod]
    balance_sheet: List[BalanceSheetPeriod]
    cash_flow: List[CashFlowPeriod]
    data_unavailable: Optional[bool] = None

class RatiosRequest(BaseModel):
    symbol: str = Field(..., description="Stock symbol")

class RatiosResponse(BaseModel):
    symbol: str
    pe: Optional[float] = None
    pb: Optional[float] = None
    roe: Optional[float] = None
    roce: Optional[float] = None
    debt_equity: Optional[float] = None
    current_ratio: Optional[float] = None
    interest_coverage: Optional[float] = None
    dividend_yield: Optional[float] = None
    revenue_growth_yoy: Optional[float] = None
    profit_growth_yoy: Optional[float] = None
    data_unavailable: Optional[bool] = None

class CompanyInfoRequest(BaseModel):
    symbol: str = Field(..., description="Stock symbol")

class CompanyInfoResponse(BaseModel):
    symbol: str
    name: Optional[str] = None
    sector: Optional[str] = None
    industry: Optional[str] = None
    market_cap: Optional[float] = None
    description: Optional[str] = None
    exchange: Optional[str] = None
    nse_symbol: Optional[str] = None
    bse_code: Optional[str] = None
    data_unavailable: Optional[bool] = None
