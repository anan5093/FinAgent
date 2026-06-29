import uuid
from datetime import datetime
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from app.intent.schemas import ClassificationResult, IntentType

class AgentTask(BaseModel):
    task_id: str
    correlation_id: str
    agent_type: str
    payload: Dict[str, Any]
    priority: int = 2
    timeout_seconds: int = 15
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())

class QueryDecomposer:
    def _get_sector_stocks(self, sector: str) -> List[str]:
        sec = sector.lower()
        if "tech" in sec:
            return ["TCS.NS", "INFY.NS", "WIPRO.NS", "HCLTECH.NS", "TECHM.NS"]
        elif "finance" in sec or "banking" in sec or "financial" in sec:
            return ["HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS", "AXISBANK.NS", "KOTAKBANK.NS"]
        elif "energy" in sec:
            return ["RELIANCE.NS", "ONGC.NS", "NTPC.NS", "POWERGRID.NS", "BPCL.NS"]
        elif "health" in sec or "pharma" in sec:
            return ["SUNPHARMA.NS", "CIPLA.NS", "DRREDDY.NS", "APOLLOHOSP.NS", "DIVISLAB.NS"]
        else:
            return ["TCS.NS", "RELIANCE.NS", "INFY.NS", "HDFCBANK.NS", "LT.NS"]

    def decompose(self, result: ClassificationResult, user_context: Dict[str, Any]) -> List[AgentTask]:
        correlation_id = str(uuid.uuid4())
        tasks = []
        
        symbols = result.entities.symbols
        # If no symbol was parsed but it's an equity/trade query, fallback to RELIANCE.NS
        if not symbols and result.intent in [IntentType.equity_analysis, IntentType.trade_setup, IntentType.comparison]:
            symbols = ["RELIANCE.NS"]
            
        if result.intent == IntentType.equity_analysis:
            symbol = symbols[0]
            # 1. News task
            tasks.append(AgentTask(
                task_id=str(uuid.uuid4()),
                correlation_id=correlation_id,
                agent_type="news",
                payload={"symbol": symbol, "days": 30},
                priority=2,
                timeout_seconds=15
            ))
            # 2. Technical task
            tasks.append(AgentTask(
                task_id=str(uuid.uuid4()),
                correlation_id=correlation_id,
                agent_type="technical",
                payload={"symbol": symbol, "indicators": ["RSI", "MACD", "EMA_50", "EMA_200", "BB", "SMA_200"], "period": "3m"},
                priority=2,
                timeout_seconds=15
            ))
            # 3. Fundamental task
            tasks.append(AgentTask(
                task_id=str(uuid.uuid4()),
                correlation_id=correlation_id,
                agent_type="fundamental",
                payload={"symbol": symbol, "periods": 4},
                priority=2,
                timeout_seconds=15
            ))
            # 4. Risk task
            tasks.append(AgentTask(
                task_id=str(uuid.uuid4()),
                correlation_id=correlation_id,
                agent_type="risk",
                payload={"symbol": symbol, "window": 252, "type": "equity"},
                priority=2,
                timeout_seconds=15
            ))
            
        elif result.intent == IntentType.comparison:
            for symbol in symbols[:3]: # Limit to comparing top 3 symbols
                # Fundamental task
                tasks.append(AgentTask(
                    task_id=str(uuid.uuid4()),
                    correlation_id=correlation_id,
                    agent_type="fundamental",
                    payload={"symbol": symbol, "periods": 4},
                    priority=2,
                    timeout_seconds=15
                ))
                # Technical task
                tasks.append(AgentTask(
                    task_id=str(uuid.uuid4()),
                    correlation_id=correlation_id,
                    agent_type="technical",
                    payload={"symbol": symbol, "indicators": ["RSI", "MACD", "EMA_50", "BB"], "period": "3m"},
                    priority=2,
                    timeout_seconds=15
                ))
                # News task
                tasks.append(AgentTask(
                    task_id=str(uuid.uuid4()),
                    correlation_id=correlation_id,
                    agent_type="news",
                    payload={"symbol": symbol, "days": 30},
                    priority=3,
                    timeout_seconds=15
                ))
                
        elif result.intent == IntentType.portfolio_review:
            portfolio_id = user_context.get("portfolio_id") or "default-portfolio-uuid"
            # Portfolio holdings retrieval task
            tasks.append(AgentTask(
                task_id=str(uuid.uuid4()),
                correlation_id=correlation_id,
                agent_type="portfolio",
                payload={"portfolio_id": portfolio_id},
                priority=1,
                timeout_seconds=10
            ))
            # Portfolio risk calculation task
            tasks.append(AgentTask(
                task_id=str(uuid.uuid4()),
                correlation_id=correlation_id,
                agent_type="risk",
                payload={"portfolio_id": portfolio_id, "type": "portfolio"},
                priority=1,
                timeout_seconds=15
            ))
            
        elif result.intent == IntentType.trade_setup:
            symbol = symbols[0]
            tasks.append(AgentTask(
                task_id=str(uuid.uuid4()),
                correlation_id=correlation_id,
                agent_type="technical",
                payload={"symbol": symbol, "indicators": ["RSI", "MACD", "EMA_50", "EMA_200", "BB", "SMA_200"], "period": "3m", "trade_setup": True},
                priority=1,
                timeout_seconds=15
            ))
            
        elif result.intent == IntentType.sector_analysis:
            sector = result.entities.sectors[0] if result.entities.sectors else "Technology"
            sector_stocks = self._get_sector_stocks(sector)
            
            # Technical tasks for top stocks
            for symbol in sector_stocks[:4]:
                tasks.append(AgentTask(
                    task_id=str(uuid.uuid4()),
                    correlation_id=correlation_id,
                    agent_type="technical",
                    payload={"symbol": symbol, "indicators": ["RSI", "EMA_50"], "period": "3m"},
                    priority=3,
                    timeout_seconds=15
                ))
                
            # Sector-wide news search
            tasks.append(AgentTask(
                task_id=str(uuid.uuid4()),
                correlation_id=correlation_id,
                agent_type="news",
                payload={"entity": sector, "days": 30},
                priority=2,
                timeout_seconds=15
            ))
            
        elif result.intent == IntentType.market_overview:
            # Macro News Feed
            tasks.append(AgentTask(
                task_id=str(uuid.uuid4()),
                correlation_id=correlation_id,
                agent_type="news",
                payload={"category": "macro", "max_results": 10},
                priority=2,
                timeout_seconds=15
            ))
            # Index Technical analysis (Nifty 50 and Sensex)
            for idx in ["^NSEI", "^BSENI"]:
                tasks.append(AgentTask(
                    task_id=str(uuid.uuid4()),
                    correlation_id=correlation_id,
                    agent_type="technical",
                    payload={"symbol": idx, "indicators": ["RSI", "EMA_50", "EMA_200"], "period": "3m"},
                    priority=2,
                    timeout_seconds=15
                ))
                
        elif result.intent == IntentType.risk_query:
            symbol = symbols[0] if symbols else "RELIANCE.NS"
            tasks.append(AgentTask(
                task_id=str(uuid.uuid4()),
                correlation_id=correlation_id,
                agent_type="risk",
                payload={"symbol": symbol, "window": 252, "type": "equity"},
                priority=1,
                timeout_seconds=15
            ))
            
        return tasks
