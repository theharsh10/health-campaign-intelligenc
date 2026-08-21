import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class MarketData:
    def __init__(self, smart_api):
        self.smart_api = smart_api

    def get_ltp(self, exchange: str, trading_symbol: str, symbol_token: str) -> float:
        response = self.smart_api.ltpData(exchange, trading_symbol, symbol_token)
        if not response.get("status"):
            raise RuntimeError(f"LTP fetch failed: {response.get('message')}")
        return float(response["data"]["ltp"])

    def get_historical_candles(
        self,
        exchange: str,
        symbol_token: str,
        interval: str,
        from_date: datetime,
        to_date: datetime,
    ) -> list:
        """interval: e.g. ONE_MINUTE, FIVE_MINUTE, ONE_DAY (see SmartAPI docs)."""
        params = {
            "exchange": exchange,
            "symboltoken": symbol_token,
            "interval": interval,
            "fromdate": from_date.strftime("%Y-%m-%d %H:%M"),
            "todate": to_date.strftime("%Y-%m-%d %H:%M"),
        }
        response = self.smart_api.getCandleData(params)
        if not response.get("status"):
            raise RuntimeError(f"Historical data fetch failed: {response.get('message')}")
        return response["data"]
