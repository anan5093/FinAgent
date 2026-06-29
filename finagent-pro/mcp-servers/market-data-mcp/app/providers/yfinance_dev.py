import yfinance as yf
import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any
from app.providers.base import MarketDataProvider

logger = logging.getLogger(__name__)

class YFinanceDevProvider(MarketDataProvider):
    def _get_base_price(self, symbol: str) -> float:
        sym = symbol.upper().split(".")[0]
        mapping = {
            "RELIANCE": 2850.50,
            "INFY": 1620.40,
            "TCS": 3820.10,
            "HDFCBANK": 1580.00,
            "AAPL": 175.20,
            "MSFT": 420.50,
            "GOOGL": 172.30
        }
        return mapping.get(sym, 1250.0)

    async def get_price(self, symbol: str) -> Dict[str, Any]:
        clean_symbol = symbol.strip().upper()
        try:
            ticker = yf.Ticker(clean_symbol)
            df = ticker.history(period="5d")
            if df.empty:
                raise ValueError(f"No pricing data found for symbol: {symbol}")
                
            current_price = float(df["Close"].iloc[-1])
            if len(df) > 1:
                prev_price = float(df["Close"].iloc[-2])
                change = current_price - prev_price
                change_pct = (change / prev_price) * 100
            else:
                change = 0.0
                change_pct = 0.0
                
            volume = int(df["Volume"].iloc[-1]) if "Volume" in df.columns else 0
            info = ticker.info
            market_cap = info.get("marketCap", 0) or info.get("market_cap", 0) or 0
            
            return {
                "symbol": symbol,
                "price": round(current_price, 2),
                "change": round(change, 2),
                "change_pct": round(change_pct, 2),
                "volume": volume,
                "market_cap": market_cap,
                "timestamp": datetime.now().isoformat(),
                "source": "yfinance_dev"
            }
        except Exception as e:
            logger.warning(f"yfinance failed to fetch price for {symbol}: {e}. Falling back to mock data.")
            base_price = self._get_base_price(clean_symbol)
            # deterministic mock deviation
            day_of_year = datetime.now().timetuple().tm_yday
            np.random.seed(day_of_year + hash(clean_symbol) % 10000)
            change_pct = np.random.uniform(-1.5, 1.8)
            change = base_price * (change_pct / 100.0)
            price = base_price + change
            
            return {
                "symbol": symbol,
                "price": round(price, 2),
                "change": round(change, 2),
                "change_pct": round(change_pct, 2),
                "volume": 2500000,
                "market_cap": int(base_price * 5000000),
                "timestamp": datetime.now().isoformat(),
                "source": "yfinance_dev_mock_fallback"
            }

    async def get_historical(self, symbol: str, period: str, interval: str) -> Dict[str, Any]:
        clean_symbol = symbol.strip().upper()
        try:
            period_map = {
                "1d": "1d", "5d": "5d", "1m": "1mo", "3m": "3mo", 
                "6m": "6mo", "1y": "1y", "2y": "2y", "5y": "5y", 
                "10y": "10y", "ytd": "ytd", "max": "max"
            }
            interval_map = {
                "1m": "1m", "2m": "2m", "5m": "5m", "15m": "15m", 
                "30m": "30m", "60m": "60m", "90m": "90m", "1h": "1h", 
                "1d": "1d", "5d": "5d", "1wk": "1wk", "1mo": "1mo", "3mo": "3mo"
            }
            
            yf_period = period_map.get(period, "3mo")
            yf_interval = interval_map.get(interval, "1d")
            
            ticker = yf.Ticker(clean_symbol)
            df = ticker.history(period=yf_period, interval=yf_interval)
            
            if df.empty:
                raise ValueError(f"No historical data found for symbol: {symbol}")
                
            candles = []
            for index, row in df.iterrows():
                candles.append({
                    "open": round(float(row["Open"]), 2),
                    "high": round(float(row["High"]), 2),
                    "low": round(float(row["Low"]), 2),
                    "close": round(float(row["Close"]), 2),
                    "volume": int(row["Volume"]) if "Volume" in row else 0,
                    "timestamp": index.isoformat()
                })
                
            return {
                "symbol": symbol,
                "candles": candles
            }
        except Exception as e:
            logger.warning(f"yfinance failed to fetch historical candles for {symbol}: {e}. Falling back to mock data.")
            base_price = self._get_base_price(clean_symbol)
            
            # Map period to number of days
            days = {"1d": 1, "5d": 5, "1m": 30, "3m": 90, "6m": 180, "1y": 365}.get(period, 90)
            candles = []
            
            # Seed based on symbol to get a consistent path for the mock run
            np.random.seed(hash(clean_symbol) % 10000)
            current_close = base_price
            start_date = datetime.now() - timedelta(days=days)
            
            for i in range(days):
                candle_date = start_date + timedelta(days=i)
                # Skip weekends
                if candle_date.weekday() >= 5:
                    continue
                change = current_close * np.random.uniform(-0.02, 0.022)
                close_p = current_close + change
                open_p = current_close
                high_p = max(open_p, close_p) + (current_close * np.random.uniform(0, 0.01))
                low_p = min(open_p, close_p) - (current_close * np.random.uniform(0, 0.01))
                
                candles.append({
                    "open": round(open_p, 2),
                    "high": round(high_p, 2),
                    "low": round(low_p, 2),
                    "close": round(close_p, 2),
                    "volume": int(np.random.randint(1000000, 5000000)),
                    "timestamp": candle_date.strftime("%Y-%m-%dT00:00:00")
                })
                current_close = close_p
                
            return {
                "symbol": symbol,
                "candles": candles
            }

    async def get_indicators(self, symbol: str, indicators: List[str], period: str) -> Dict[str, Any]:
        clean_symbol = symbol.strip().upper()
        try:
            ticker = yf.Ticker(clean_symbol)
            df = ticker.history(period="1y", interval="1d")
            
            if df.empty or len(df) < 20:
                raise ValueError(f"Insufficient history to compute indicators for: {symbol}")
                
            close_series = df["Close"]
            results = {}
            
            # RSI (14-period)
            delta = close_series.diff()
            gain = delta.clip(lower=0)
            loss = -delta.clip(upper=0)
            avg_gain = gain.ewm(com=13, adjust=False).mean()
            avg_loss = loss.ewm(com=13, adjust=False).mean()
            rs = avg_gain / avg_loss.replace(0, np.nan)
            rsi = 100 - (100 / (1 + rs))
            results["rsi"] = round(float(rsi.iloc[-1]), 2) if not pd.isna(rsi.iloc[-1]) else None

            # MACD (12, 26, 9)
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

            # Bollinger Bands (20, 2)
            middle_band = close_series.rolling(window=20).mean()
            std_dev = close_series.rolling(window=20).std()
            upper_band = middle_band + (std_dev * 2)
            lower_band = middle_band - (std_dev * 2)
            results["bb"] = {
                "upper": round(float(upper_band.iloc[-1]), 2) if not pd.isna(upper_band.iloc[-1]) else None,
                "middle": round(float(middle_band.iloc[-1]), 2) if not pd.isna(middle_band.iloc[-1]) else None,
                "lower": round(float(lower_band.iloc[-1]), 2) if not pd.isna(lower_band.iloc[-1]) else None
            }
        except Exception as e:
            logger.warning(f"yfinance failed to fetch indicators for {symbol}: {e}. Falling back to mock data.")
            base_price = self._get_base_price(clean_symbol)
            day_of_year = datetime.now().timetuple().tm_yday
            np.random.seed(day_of_year + hash(clean_symbol) % 10000)
            
            results = {
                "rsi": round(np.random.uniform(40, 68), 2),
                "macd": {
                    "value": round(np.random.uniform(-5.0, 15.0), 2),
                    "signal": round(np.random.uniform(-4.0, 12.0), 2),
                    "histogram": round(np.random.uniform(-1.0, 3.0), 2)
                },
                "ema_50": round(base_price * np.random.uniform(0.97, 1.02), 2),
                "ema_200": round(base_price * np.random.uniform(0.94, 0.99), 2),
                "sma_200": round(base_price * np.random.uniform(0.93, 0.98), 2),
                "bb": {
                    "upper": round(base_price * 1.06, 2),
                    "middle": round(base_price, 2),
                    "lower": round(base_price * 0.94, 2)
                }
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
        day_of_year = datetime.now().timetuple().tm_yday
        np.random.seed(day_of_year)
        
        multiplier = {"1d": 0.5, "5d": 1.2, "1m": 3.0, "3m": 6.5, "1y": 15.0}.get(period, 1.0)
        
        sectors_data = [
            ("Technology", 1.8 * multiplier, ["TCS", "INFY"]),
            ("Financial Services", 0.5 * multiplier, ["HDFCBANK", "ICICIBANK"]),
            ("Energy", -0.2 * multiplier, ["RELIANCE", "ONGC"]),
            ("Healthcare", 0.9 * multiplier, ["SUNPHARMA", "REDDY"]),
            ("Consumer Cyclical", 1.2 * multiplier, ["TATAMOTORS", "MARUTI"]),
            ("Consumer Defensive", 0.4 * multiplier, ["HINDUNILVR", "ITC"]),
            ("Industrials", 1.5 * multiplier, ["LT", "SIEMENS"]),
        ]
        
        sectors = []
        for name, base_ret, stocks in sectors_data:
            rand_var = np.random.uniform(-0.3, 0.3) * multiplier
            return_pct = round(base_ret + rand_var, 2)
            sectors.append({
                "sector": name,
                "return_pct": return_pct,
                "top_stocks": stocks
            })
            
        sectors.sort(key=lambda x: x["return_pct"], reverse=True)
        return {"sectors": sectors}
