import httpx
import pandas as pd
import numpy as np
from typing import List, Dict, Any
from app.providers.base import MarketDataProvider
from app.config import settings

class AlphaVantageProvider(MarketDataProvider):
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://www.alphavantage.co/query"

    async def get_price(self, symbol: str) -> Dict[str, Any]:
        clean_symbol = symbol.strip().upper()
        async with httpx.AsyncClient() as client:
            resp = await client.get(self.base_url, params={
                "function": "GLOBAL_QUOTE",
                "symbol": clean_symbol,
                "apikey": self.api_key
            })
            resp.raise_for_status()
            data = resp.json()
            quote = data.get("Global Quote", {})
            if not quote:
                raise ValueError(f"Failed to fetch quote from Alpha Vantage for {symbol}: {data}")
            
            price = float(quote.get("05. price", 0))
            change = float(quote.get("09. change", 0))
            change_pct = float(quote.get("10. change percent", "0").replace("%", ""))
            volume = int(quote.get("06. volume", 0))
            
            return {
                "symbol": symbol,
                "price": round(price, 2),
                "change": round(change, 2),
                "change_pct": round(change_pct, 2),
                "volume": volume,
                "market_cap": 0,  # Alpha Vantage global quote does not contain market cap
                "timestamp": quote.get("07. latest trading day", ""),
                "source": "alpha_vantage"
            }

    async def get_historical(self, symbol: str, period: str, interval: str) -> Dict[str, Any]:
        clean_symbol = symbol.strip().upper()
        outputsize = "full" if period in ["1y", "2y", "5y", "10y", "max"] else "compact"
        async with httpx.AsyncClient() as client:
            resp = await client.get(self.base_url, params={
                "function": "TIME_SERIES_DAILY",
                "symbol": clean_symbol,
                "outputsize": outputsize,
                "apikey": self.api_key
            })
            resp.raise_for_status()
            data = resp.json()
            time_series = data.get("Time Series (Daily)", {})
            if not time_series:
                raise ValueError(f"Failed to fetch historical series from Alpha Vantage for {symbol}: {data}")
            
            candles = []
            for date_str, values in time_series.items():
                candles.append({
                    "open": round(float(values["1. open"]), 2),
                    "high": round(float(values["2. high"]), 2),
                    "low": round(float(values["3. low"]), 2),
                    "close": round(float(values["4. close"]), 2),
                    "volume": int(values["5. volume"]),
                    "timestamp": date_str
                })
            
            candles.sort(key=lambda x: x["timestamp"])
            return {
                "symbol": symbol,
                "candles": candles
            }

    async def get_indicators(self, symbol: str, indicators: List[str], period: str) -> Dict[str, Any]:
        hist = await self.get_historical(symbol, period="1y", interval="1d")
        candles = hist["candles"]
        if len(candles) < 20:
            raise ValueError(f"Insufficient history for indicators: {symbol}")
            
        df = pd.DataFrame(candles)
        df.set_index("timestamp", inplace=True)
        close_series = df["close"]
        
        results = {}
        
        # RSI
        delta = close_series.diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)
        avg_gain = gain.ewm(com=13, adjust=False).mean()
        avg_loss = loss.ewm(com=13, adjust=False).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        rsi = 100 - (100 / (1 + rs))
        results["rsi"] = round(float(rsi.iloc[-1]), 2) if not pd.isna(rsi.iloc[-1]) else None

        # MACD
        ema12 = close_series.ewm(span=12, adjust=False).mean()
        ema26 = close_series.ewm(span=26, adjust=False).mean()
        macd_line = ema12 - ema26
        signal_line = macd_line.ewm(span=9, adjust=False).mean()
        macd_hist = macd_line - signal_line
        results["macd"] = {
            "value": round(float(macd_line.iloc[-1]), 2) if not pd.isna(macd_line.iloc[-1]) else None,
            "signal": round(float(signal_line.iloc[-1]), 2) if not pd.isna(signal_line.iloc[-1]) else None,
            "histogram": round(float(macd_hist.iloc[-1]), 2) if not pd.isna(macd_hist.iloc[-1]) else None
        }

        # EMA 50
        ema_50 = close_series.ewm(span=50, adjust=False).mean()
        results["ema_50"] = round(float(ema_50.iloc[-1]), 2) if not pd.isna(ema_50.iloc[-1]) else None

        # EMA 200
        if len(close_series) >= 200:
            ema_200 = close_series.ewm(span=200, adjust=False).mean()
            results["ema_200"] = round(float(ema_200.iloc[-1]), 2) if not pd.isna(ema_200.iloc[-1]) else None
        else:
            results["ema_200"] = None

        # SMA 200
        if len(close_series) >= 200:
            sma_200 = close_series.rolling(window=200).mean()
            results["sma_200"] = round(float(sma_200.iloc[-1]), 2) if not pd.isna(sma_200.iloc[-1]) else None
        else:
            results["sma_200"] = None

        # Bollinger Bands
        middle_band = close_series.rolling(window=20).mean()
        std_dev = close_series.rolling(window=20).std()
        upper_band = middle_band + (std_dev * 2)
        lower_band = middle_band - (std_dev * 2)
        results["bb"] = {
            "upper": round(float(upper_band.iloc[-1]), 2) if not pd.isna(upper_band.iloc[-1]) else None,
            "middle": round(float(middle_band.iloc[-1]), 2) if not pd.isna(middle_band.iloc[-1]) else None,
            "lower": round(float(lower_band.iloc[-1]), 2) if not pd.isna(lower_band.iloc[-1]) else None
        }
        
        filtered_indicators = {}
        for ind in indicators:
            ind_lower = ind.lower()
            if ind_lower in results:
                filtered_indicators[ind_lower] = results[ind_lower]
                
        return {
            "symbol": symbol,
            "indicators": filtered_indicators
        }

    async def get_sector_performance(self, period: str) -> Dict[str, Any]:
        # Direct fallback to local calculator since AV's SECTOR API is restricted/unstable
        from app.providers.yfinance_dev import YFinanceDevProvider
        dev = YFinanceDevProvider()
        return await dev.get_sector_performance(period)
