from abc import ABC, abstractmethod
from typing import List, Dict, Any

class MarketDataProvider(ABC):
    @abstractmethod
    async def get_price(self, symbol: str) -> Dict[str, Any]:
        """
        Fetch real-time price info for a symbol.
        """
        pass

    @abstractmethod
    async def get_historical(self, symbol: str, period: str, interval: str) -> Dict[str, Any]:
        """
        Fetch historical candle data.
        """
        pass

    @abstractmethod
    async def get_indicators(self, symbol: str, indicators: List[str], period: str) -> Dict[str, Any]:
        """
        Fetch technical indicator calculations.
        """
        pass

    @abstractmethod
    async def get_sector_performance(self, period: str) -> Dict[str, Any]:
        """
        Fetch sector performance returns.
        """
        pass
