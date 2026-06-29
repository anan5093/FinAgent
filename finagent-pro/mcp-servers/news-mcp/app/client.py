import httpx
from typing import Dict, Any, List
from app.config import settings
from app.schemas import Article, EarningsDetail
from datetime import datetime, timedelta
import random

class NewsClient:
    def __init__(self, provider: str, api_key: str | None):
        self.provider = provider.strip().lower()
        self.api_key = api_key

    async def search_news(self, entity: str, from_date: str | None = None, to_date: str | None = None, max_results: int = 20) -> Dict[str, Any]:
        if self.provider == "newsdata_io" and self.api_key:
            return await self._search_newsdata_io(entity, from_date, to_date, max_results)
        elif self.provider == "newsapi_org" and self.api_key:
            return await self._search_newsapi_org(entity, from_date, to_date, max_results)
        else:
            return self._mock_search_news(entity, max_results)

    async def get_market_news(self, category: str, max_results: int = 10) -> Dict[str, Any]:
        if self.provider == "newsdata_io" and self.api_key:
            return await self._market_newsdata_io(category, max_results)
        elif self.provider == "newsapi_org" and self.api_key:
            return await self._market_newsapi_org(category, max_results)
        else:
            return self._mock_market_news(category, max_results)

    async def get_earnings_news(self, symbol: str, periods: int = 3) -> Dict[str, Any]:
        # Query with symbol + "earnings"
        search_query = f"{symbol} earnings"
        res = await self.search_news(search_query, max_results=periods)
        articles = res.get("articles", [])
        
        earnings = []
        for a in articles:
            earnings.append({
                "date": a.get("published_at", datetime.now().strftime("%Y-%m-%d")),
                "eps_actual": None,  # NOTE: eps fields populated by Finance MCP, not News MCP
                "eps_estimate": None,
                "surprise_pct": None,
                "headline": a.get("headline", ""),
                "url": a.get("url", "")
            })
        return {"earnings": earnings}

    async def _search_newsdata_io(self, entity: str, from_date: str | None, to_date: str | None, max_results: int) -> Dict[str, Any]:
        url = "https://newsdata.io/api/1/news"
        params = {
            "apikey": self.api_key,
            "q": entity,
            "language": "en"
        }
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
            results = data.get("results", [])
            articles = []
            for r in results[:max_results]:
                articles.append({
                    "headline": r.get("title", ""),
                    "url": r.get("link", ""),
                    "source": r.get("source_id", "newsdata.io"),
                    "published_at": r.get("pubDate", ""),
                    "snippet": r.get("description", "") or r.get("content", "") or ""
                })
            return {"articles": articles, "total_found": len(results)}

    async def _search_newsapi_org(self, entity: str, from_date: str | None, to_date: str | None, max_results: int) -> Dict[str, Any]:
        url = "https://newsapi.org/v2/everything"
        params = {
            "apiKey": self.api_key,
            "q": entity,
            "language": "en",
            "pageSize": min(max_results, 100)
        }
        if from_date:
            params["from"] = from_date
        if to_date:
            params["to"] = to_date
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
            results = data.get("articles", [])
            articles = []
            for r in results:
                articles.append({
                    "headline": r.get("title", ""),
                    "url": r.get("url", ""),
                    "source": r.get("source", {}).get("name", "NewsAPI"),
                    "published_at": r.get("publishedAt", ""),
                    "snippet": r.get("description", "") or ""
                })
            return {"articles": articles, "total_found": data.get("totalResults", len(articles))}

    async def _market_newsdata_io(self, category: str, max_results: int) -> Dict[str, Any]:
        url = "https://newsdata.io/api/1/news"
        nd_category = "business"
        if category == "macro":
            nd_category = "business,politics"
        params = {
            "apikey": self.api_key,
            "category": nd_category,
            "language": "en"
        }
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
            results = data.get("results", [])
            articles = []
            for r in results[:max_results]:
                articles.append({
                    "headline": r.get("title", ""),
                    "url": r.get("link", ""),
                    "source": r.get("source_id", "newsdata.io"),
                    "published_at": r.get("pubDate", ""),
                    "snippet": r.get("description", "") or ""
                })
            return {"articles": articles}

    async def _market_newsapi_org(self, category: str, max_results: int) -> Dict[str, Any]:
        url = "https://newsapi.org/v2/top-headlines"
        params = {
            "apiKey": self.api_key,
            "category": "business",
            "language": "en",
            "pageSize": max_results
        }
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
            results = data.get("articles", [])
            articles = []
            for r in results:
                articles.append({
                    "headline": r.get("title", ""),
                    "url": r.get("url", ""),
                    "source": r.get("source", {}).get("name", "NewsAPI"),
                    "published_at": r.get("publishedAt", ""),
                    "snippet": r.get("description", "") or ""
                })
            return {"articles": articles}

    def _mock_search_news(self, entity: str, max_results: int) -> Dict[str, Any]:
        headlines = [
            f"{entity} shares rally on positive analyst sentiment",
            f"Regulatory update affecting {entity} operational guidelines",
            f"Market analyst projects strong quarterly growth for {entity}",
            f"{entity} CEO comments on future expansion plans",
            f"Investors watch {entity} performance ahead of index review",
            f"New tech integration announced by {entity} team",
            f"How macroeconomic headwinds might impact {entity} stock",
            f"{entity} completes strategic acquisition of boutique competitor",
        ]
        sources = ["Bloomberg", "Reuters", "Financial Times", "Moneycontrol", "Mint"]
        
        articles = []
        random.seed(entity)
        for i in range(min(max_results, len(headlines))):
            pub_date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%dT%H:%M:%SZ")
            articles.append({
                "headline": headlines[i],
                "url": f"https://example.com/news/{entity.lower().replace(' ', '-')}-{i}",
                "source": random.choice(sources),
                "published_at": pub_date,
                "snippet": f"This is a mock news snippet for {entity} discussing recent economic trends and strategic moves."
            })
        return {"articles": articles, "total_found": len(articles)}

    def _mock_market_news(self, category: str, max_results: int) -> Dict[str, Any]:
        headlines = {
            "earnings": [
                "Tech giants post strong Q1 earnings beating Wall Street estimates",
                "Financial sector margins contract slightly amid interest rate shifts",
                "FMCG companies register volume growth in rural markets",
            ],
            "regulatory": [
                "SEBI tightens disclosure norms for retail derivative trading",
                "Tax department clarifies transfer pricing regulations for multi-nationals",
                "New environmental compliance rules for manufacturing units announced",
            ],
            "macro": [
                "RBI keeps repo rate unchanged, maintains hawkish stance on inflation",
                "Global supply chains ease but shipping costs remain elevated",
                "Industrial production output expands by 4.2% YoY in recent print",
            ],
            "ipo": [
                "Highly anticipated fintech IPO opens for subscription next week",
                "Unicorn startups delay public listings citing valuation concerns",
                "SME segment IPOs continue to show bumper listing gains",
            ],
            "mergers": [
                "Conglomerate announces merger of major retail and telecom arms",
                "Cross-border pharma acquisition cleared by competition commission",
                "Banking merger implementation on track for next quarter",
            ]
        }
        
        category_news = headlines.get(category, headlines["macro"])
        articles = []
        for i in range(min(max_results, len(category_news))):
            pub_date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%dT%H:%M:%SZ")
            articles.append({
                "headline": category_news[i],
                "url": f"https://example.com/market-news/{category}-{i}",
                "source": "Financial Chronicle",
                "published_at": pub_date,
                "snippet": f"Market updates on category {category}. Details regarding regulatory, institutional, and retail flow shifts."
            })
        return {"articles": articles}
