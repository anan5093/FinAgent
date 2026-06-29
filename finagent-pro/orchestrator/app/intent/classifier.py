import re
import json
import logging
from typing import Dict, Any, List
from app.config import settings
from app.intent.schemas import ClassificationResult, IntentType, Entities
from app.synthesis.prompts import INTENT_CLASSIFIER_PROMPT

logger = logging.getLogger(__name__)

def regex_classify(query: str) -> ClassificationResult:
    q = query.lower()
    
    # Extract potential symbols (e.g. AAPL, INFY.NS, RELIANCE.NS)
    symbols = []
    ticker_pattern = re.compile(r'\b[a-zA-Z]{2,10}(?:\.NS|\.BO)?\b')
    potential_tickers = ticker_pattern.findall(query)
    for t in potential_tickers:
        t_upper = t.upper()
        if t_upper not in ["WHAT", "HOW", "WHY", "WHO", "WHEN", "RISK", "STOCK", "PORTFOLIO", "SECTOR", "THE", "AND", "FOR", "VS", "COMPARE"]:
            symbols.append(t_upper)
            
    # Deduplicate
    symbols = list(dict.fromkeys(symbols))
            
    # Extract potential sectors
    sectors = []
    for s in ["tech", "technology", "financial", "finance", "banking", "energy", "healthcare", "pharma", "fmcg", "auto", "industrial", "real estate"]:
        if s in q:
            sectors.append(s.capitalize())
            
    # Classify intent
    if "compare" in q or "versus" in q or " vs " in q:
        intent = IntentType.comparison
    elif "portfolio" in q or "holding" in q or "position" in q:
        intent = IntentType.portfolio_review
    elif "risk" in q or "volatility" in q or "drawdown" in q:
        intent = IntentType.risk_query
    elif "sector" in q or "industry" in q:
        intent = IntentType.sector_analysis
    elif "setup" in q or "target" in q or "stop loss" in q or "stop-loss" in q or "entry" in q:
        intent = IntentType.trade_setup
    elif "document" in q or "upload" in q or "report" in q or "qa" in q:
        intent = IntentType.document_qa
    elif "market" in q or "nifty" in q or "sensex" in q or "index" in q or "macro" in q:
        intent = IntentType.market_overview
    else:
        intent = IntentType.equity_analysis
        
    return ClassificationResult(
        intent=intent,
        entities=Entities(symbols=symbols, sectors=sectors, document_ref=None),
        confidence=0.8,
        raw_query=query
    )

class IntentClassifier:
    async def classify(self, query: str) -> ClassificationResult:
        query_strip = query.strip()
        
        # 1. Try Anthropic Claude
        if settings.ANTHROPIC_API_KEY:
            try:
                from anthropic import AsyncAnthropic
                client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
                resp = await client.messages.create(
                    model="claude-3-haiku-20240307",
                    max_tokens=200,
                    system=INTENT_CLASSIFIER_PROMPT,
                    messages=[{"role": "user", "content": query_strip}]
                )
                text_content = resp.content[0].text
                data = json.loads(text_content)
                return ClassificationResult(
                    intent=IntentType(data["intent"]),
                    entities=Entities(
                        symbols=data.get("entities", {}).get("symbols", []),
                        sectors=data.get("entities", {}).get("sectors", []),
                        document_ref=data.get("entities", {}).get("document_ref")
                    ),
                    confidence=float(data.get("confidence", 0.9)),
                    raw_query=query_strip
                )
            except Exception as e:
                logger.warning(f"Anthropic classification failed: {e}. Falling back to regex.")
                
        # 2. Try OpenAI GPT
        if settings.OPENAI_API_KEY:
            try:
                from openai import AsyncOpenAI
                client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
                resp = await client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": INTENT_CLASSIFIER_PROMPT},
                        {"role": "user", "content": query_strip}
                    ],
                    max_tokens=200,
                    response_format={"type": "json_object"}
                )
                text_content = resp.choices[0].message.content
                data = json.loads(text_content)
                return ClassificationResult(
                    intent=IntentType(data["intent"]),
                    entities=Entities(
                        symbols=data.get("entities", {}).get("symbols", []),
                        sectors=data.get("entities", {}).get("sectors", []),
                        document_ref=data.get("entities", {}).get("document_ref")
                    ),
                    confidence=float(data.get("confidence", 0.9)),
                    raw_query=query_strip
                )
            except Exception as e:
                logger.warning(f"OpenAI classification failed: {e}. Falling back to regex.")
                
        # 3. Fallback to Regex
        return regex_classify(query_strip)
