import json
import asyncio
import logging
from typing import Dict, Any, AsyncIterator
from app.config import settings
from app.synthesis.prompts import REPORT_SYNTHESIS_PROMPT

logger = logging.getLogger(__name__)

class ReportSynthesizer:
    def _generate_mock_report(self, intent: str, results: Dict[str, Any]) -> str:
        symbol = "Unknown"
        # Find symbol from first available data block
        for k, v in results.items():
            if v.get("data") and isinstance(v["data"], dict) and "symbol" in v["data"]:
                symbol = v["data"]["symbol"]
                break
                
        lines = [
            f"# Investment Research Report: {symbol}",
            f"**Query Context:** {intent.replace('_', ' ').title()}",
            f"**Synthesized On:** {datetime_str()} | **Source:** FinAgent Pro Intelligence Hub",
            "",
            "## Executive Summary",
            f"This report compiles multi-agent analyses for **{symbol}** covering technical trends, fundamental financials, market sentiment, and risk metrics. Below is the structured breakdown of findings."
        ]
        
        # 1. Technical Analysis Section
        tech = results.get("technical", {})
        if tech.get("status") == "success" and tech.get("data"):
            data = tech["data"]
            trend = data.get("trend", "Neutral").upper()
            lines.extend([
                "",
                "## 1. Technical Analysis",
                f"- **Overall Trend:** `{trend}`",
                f"- **Support Level:** {data.get('support', 'N/A')}",
                f"- **Resistance Level:** {data.get('resistance', 'N/A')}",
                f"- **RSI (14):** {data.get('indicators', {}).get('rsi', 'N/A')}",
                f"- **EMA 50:** {data.get('indicators', {}).get('ema_50', 'N/A')}",
                f"- **Bollinger Bands:** Upper: {data.get('indicators', {}).get('bb', {}).get('upper', 'N/A')} | Middle: {data.get('indicators', {}).get('bb', {}).get('middle', 'N/A')} | Lower: {data.get('indicators', {}).get('bb', {}).get('bb_lower', data.get('indicators', {}).get('bb', {}).get('lower', 'N/A'))}",
                "",
                f"> **Technical Sentiment Summary:** {data.get('summary', 'Price shows consolidation around key averages.')} *(Source: Market Data MCP)*"
            ])
        else:
            lines.extend(["", "## 1. Technical Analysis", "Note: Technical data was unavailable for this analysis."])
            
        # 2. Fundamental Analysis Section
        fund = results.get("fundamental", {})
        if fund.get("status") == "success" and fund.get("data"):
            data = fund["data"]
            lines.extend([
                "",
                "## 2. Fundamental Analysis",
                f"- **Company Name:** {data.get('name', symbol)}",
                f"- **Exchange:** {data.get('exchange', 'N/A')} | Sector: {data.get('sector', 'N/A')}",
                f"- **Market Capitalization:** ${data.get('market_cap', 0):,}" if data.get('market_cap') else "- **Market Capitalization:** N/A",
                f"- **Key Ratios:** PE Ratio: {data.get('pe', 'N/A')} | PB Ratio: {data.get('pb', 'N/A')} | ROE: {data.get('roe', 'N/A')}%",
                "",
                "**Quarterly Revenue & EBITDA (Trailing 2 Quarters):**"
            ])
            inc_stmt = data.get("income_statement", [])
            if inc_stmt:
                lines.append("| Quarter Ending | Total Revenue | EBITDA | Net Profit |")
                lines.append("|---|---|---|---|")
                for q in inc_stmt[:2]:
                    lines.append(f"| {q.get('period')} | ${q.get('revenue', 0):,} | ${q.get('ebitda', 0):,} | ${q.get('net_profit', 0):,} |")
            else:
                lines.append("*Detailed quarterly statements data unavailable.*")
                
            lines.append("*(Source: Finance MCP, Yahoo Finance)*")
        else:
            lines.extend(["", "## 2. Fundamental Analysis", "Note: Fundamental financials data was unavailable for this analysis."])

        # 3. Market Sentiment Analysis Section
        news = results.get("news", {})
        if news.get("status") == "success" and news.get("data"):
            data = news["data"]
            sent = data.get("sentiment", "Neutral").upper()
            lines.extend([
                "",
                "## 3. Market Sentiment Analysis",
                f"- **Aggregate News Sentiment:** `{sent}`",
                f"- **Key Articles Analysed:** {len(data.get('articles', []))} articles",
                "",
                "**Recent Flagged Headlines:**"
            ])
            for a in data.get("articles", [])[:2]:
                lines.append(f"- \"{a.get('headline')}\" *(Source: {a.get('source')} - {a.get('published_at')[:10]})*")
                
            lines.extend(["", f"> **Sentiment Context:** {data.get('summary', 'Recent news shows balanced developer and retail interest.')} *(Source: News MCP)*"])
        else:
            lines.extend(["", "## 3. Market Sentiment Analysis", "Note: News sentiment analysis data was unavailable for this analysis."])

        # 4. Risk Analysis Section
        risk = results.get("risk", {})
        if risk.get("status") == "success" and risk.get("data"):
            data = risk["data"]
            lines.extend([
                "",
                "## 4. Risk & Volatility Analysis",
                f"- **Beta (vs. Benchmark):** {data.get('beta', 'N/A')}",
                f"- **Annualized Volatility:** {data.get('volatility', 'N/A')}%",
                f"- **Maximum Drawdown (1y):** {data.get('max_drawdown', 'N/A')}%",
                f"- **VaR (95% 1-Day):** {data.get('var_95', 'N/A')}%",
                "",
                "*(Source: Risk Agent, Market Data MCP)*"
            ])
        else:
            lines.extend(["", "## 4. Risk & Volatility Analysis", "Note: Risk metrics data was unavailable for this analysis."])

        # Disclaimer
        lines.extend([
            "",
            "---",
            "⚠️ **DISCLAIMER**: This analysis is AI-generated for informational purposes only. It is not SEBI-registered financial advice. Do not make investment decisions solely on this output."
        ])
        
        return "\n".join(lines)

    async def synthesize(self, correlation_id: str, intent: str, aggregated_result: Dict[str, Any]) -> AsyncIterator[str]:
        results = aggregated_result.get("results", {})
        
        # 1. Use Anthropic if available
        if settings.ANTHROPIC_API_KEY:
            try:
                from anthropic import AsyncAnthropic
                client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
                
                prompt = (
                    f"Generate a final investment report for correlation ID: {correlation_id}. "
                    f"Intent is: {intent}.\n"
                    f"Aggregated Worker Results: {json.dumps(results, default=str)}"
                )
                
                # Use streaming API
                async with client.messages.stream(
                    model="claude-3-haiku-20240307",
                    max_tokens=1500,
                    system=REPORT_SYNTHESIS_PROMPT,
                    messages=[{"role": "user", "content": prompt}]
                ) as stream:
                    async for event in stream:
                        if event.type == "text":
                            yield event.text
                return
            except Exception as e:
                logger.warning(f"Anthropic streaming synthesis failed: {e}. Falling back to mock synthesis.")
                
        # 2. Use OpenAI if available
        if settings.OPENAI_API_KEY:
            try:
                from openai import AsyncOpenAI
                client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
                prompt = (
                    f"Generate a final investment report for correlation ID: {correlation_id}. "
                    f"Intent is: {intent}.\n"
                    f"Aggregated Worker Results: {json.dumps(results, default=str)}"
                )
                
                resp = await client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": REPORT_SYNTHESIS_PROMPT},
                        {"role": "user", "content": prompt}
                    ],
                    max_tokens=1500,
                    stream=True
                )
                async for chunk in resp:
                    if chunk.choices[0].delta.content:
                        yield chunk.choices[0].delta.content
                return
            except Exception as e:
                logger.warning(f"OpenAI streaming synthesis failed: {e}. Falling back to mock synthesis.")
                
        # 3. Fallback to Mock Streaming
        mock_report = self._generate_mock_report(intent, results)
        # Stream chunk-by-chunk to simulate LLM tokens
        chunk_size = 20
        for i in range(0, len(mock_report), chunk_size):
            yield mock_report[i:i+chunk_size]
            await asyncio.sleep(0.01) # Yield execution for real-time appearance

def datetime_str() -> str:
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
