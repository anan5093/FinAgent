from pydantic import BaseModel, Field
from typing import List, Optional

class SearchNewsRequest(BaseModel):
    entity: str = Field(..., description="Name of company or topic to search for (e.g. Reliance Industries, Infosys)")
    from_date: Optional[str] = Field(None, description="Start date (YYYY-MM-DD)")
    to_date: Optional[str] = Field(None, description="End date (YYYY-MM-DD)")
    max_results: int = Field(20, description="Maximum number of articles to return")

class Article(BaseModel):
    headline: str
    url: str
    source: str
    published_at: str
    snippet: str

class SearchNewsResponse(BaseModel):
    articles: List[Article]
    total_found: int

class MarketNewsRequest(BaseModel):
    category: str = Field("macro", description="Category of news: earnings, regulatory, macro, ipo, mergers")
    max_results: int = Field(10, description="Maximum number of articles to return")

class MarketNewsResponse(BaseModel):
    articles: List[Article]

class EarningsNewsRequest(BaseModel):
    symbol: str = Field(..., description="Stock symbol (e.g. INFY, RELIANCE)")
    periods: int = Field(3, description="Number of past quarters/earnings periods to check")

class EarningsDetail(BaseModel):
    date: str
    eps_actual: Optional[float] = None  # NOTE: eps fields populated by Finance MCP, not News MCP
    eps_estimate: Optional[float] = None # NOTE: eps fields populated by Finance MCP, not News MCP
    surprise_pct: Optional[float] = None # NOTE: eps fields populated by Finance MCP, not News MCP
    headline: str
    url: str

class EarningsNewsResponse(BaseModel):
    earnings: List[EarningsDetail]
