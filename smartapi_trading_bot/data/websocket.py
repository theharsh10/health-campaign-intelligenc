from SmartApi.smartWebSocketV2 import SmartWebSocketV2

import config
from monitoring.logger import get_logger

logger = get_logger()

# SmartWebSocketV2 exchangeType codes
EXCHANGE_TYPE = {
    "NSE_CM": 1,
    "NSE_FO": 2,
    "BSE_CM": 3,
    "BSE_FO": 4,
    "MCX_FO": 5,
}

LTP_MODE = 1
QUOTE_MODE = 2
SNAP_QUOTE_MODE = 3

# Angel One's feed sends prices as integer paise, e.g. 2453775 = 24537.75.
PRICE_SCALE = 100


def to_rupees(paise_price):
    return paise_price / PRICE_SCALE


class LiveFeed:
    """
    Thin wrapper around SmartWebSocketV2 for subscribing to live ticks.

    connect() blocks (it runs the socket's own event loop), so callers that
    need a bounded session should run it in a background thread and call
    disconnect() when done — see test_market_data.py for an example.
    """

    def __init__(self, session, on_tick):
        self.session = session
        self.on_tick = on_tick
        self.ws = SmartWebSocketV2(
            auth_token=session.auth_token,
            api_key=config.API_KEY,
            client_code=config.CLIENT_ID,
            feed_token=session.feed_token,
        )
        self._subscriptions = []
        self.ws.on_open = self._on_open
        self.ws.on_data = self._on_data
        self.ws.on_error = self._on_error
        self.ws.on_close = self._on_close

    def subscribe(self, exchange_type, tokens, mode=QUOTE_MODE):
        self._subscriptions.append(
            {"mode": mode, "tokenList": [{"exchangeType": exchange_type, "tokens": tokens}]}
        )

    def _on_open(self, wsapp):
        logger.info("WebSocket connected")
        for sub in self._subscriptions:
            self.ws.subscribe("feed", sub["mode"], sub["tokenList"])

    def _on_data(self, wsapp, tick):
        self.on_tick(tick)

    def _on_error(self, wsapp, error):
        logger.error("WebSocket error: %s", error)

    def _on_close(self, wsapp):
        logger.warning("WebSocket closed")

    def connect(self):
        self.ws.connect()

    def disconnect(self):
        self.ws.close_connection()
