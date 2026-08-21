import logging
import time
from typing import Callable, Optional

from SmartApi.smartWebSocketV2 import SmartWebSocketV2

from .auth import AngelOneSession

logger = logging.getLogger(__name__)

# Subscription modes (tick payload richness)
MODE_LTP = 1
MODE_QUOTE = 2
MODE_SNAP_QUOTE = 3

# Exchange segments, as required by the WebSocket subscribe() call.
# These are numeric and distinct from the "exch_seg" strings ("NSE"/"NFO")
# returned by the REST instrument master.
EXCHANGE_NSE_CM = 1  # NSE cash/index — e.g. NIFTY spot
EXCHANGE_NSE_FO = 2  # NSE F&O — e.g. NIFTY CE/PE, futures
EXCHANGE_BSE_CM = 3
EXCHANGE_BSE_FO = 4
EXCHANGE_MCX_FO = 5
EXCHANGE_NCX_FO = 7
EXCHANGE_CDE_FO = 13

EXCHANGE_SEGMENT_TO_TYPE = {
    "NSE": EXCHANGE_NSE_CM,
    "NFO": EXCHANGE_NSE_FO,
    "BSE": EXCHANGE_BSE_CM,
    "BFO": EXCHANGE_BSE_FO,
    "MCX": EXCHANGE_MCX_FO,
    "NCDEX": EXCHANGE_NCX_FO,
    "CDS": EXCHANGE_CDE_FO,
}

RECONNECT_DELAY_SECONDS = 5
MAX_RECONNECT_ATTEMPTS = 10


def build_token_list(*instruments: dict) -> list:
    """Groups instrument dicts (as returned by instruments.py lookups) into
    the {"exchangeType": ..., "tokens": [...]} structure subscribe() expects.
    """
    grouped: dict = {}
    for inst in instruments:
        exch_type = EXCHANGE_SEGMENT_TO_TYPE.get(inst["exch_seg"])
        if exch_type is None:
            raise ValueError(f"Unsupported exchange segment: {inst['exch_seg']}")
        grouped.setdefault(exch_type, []).append(inst["token"])

    return [{"exchangeType": exch_type, "tokens": tokens} for exch_type, tokens in grouped.items()]


class NiftyTickFeed:
    """Streams live NIFTY (index and/or CE/PE) ticks over Angel One's
    WebSocket 2.0 feed, authenticated with the session's feed token.

    Handles re-subscription on reconnect and re-login if the underlying
    session has gone stale (the feed token shares the REST session's
    lifetime, so a closed socket can mean either a transient network drop
    or an expired session).
    """

    def __init__(
        self,
        session: AngelOneSession,
        token_list: list,
        mode: int = MODE_LTP,
        on_tick: Optional[Callable[[dict], None]] = None,
        correlation_id: str = "nifty-feed",
    ):
        self.session = session
        self.token_list = token_list
        self.mode = mode
        self.correlation_id = correlation_id
        self.on_tick = on_tick or (lambda tick: logger.info("Tick: %s", tick))

        self._ws: Optional[SmartWebSocketV2] = None
        self._reconnect_attempts = 0
        self._stop = False

    def _build_socket(self) -> SmartWebSocketV2:
        ws = SmartWebSocketV2(
            self.session.auth_token,
            self.session.config.api_key,
            self.session.config.client_id,
            self.session.feed_token,
        )
        ws.on_open = self._on_open
        ws.on_data = self._on_data
        ws.on_error = self._on_error
        ws.on_close = self._on_close
        return ws

    def _on_open(self, wsapp) -> None:
        logger.info("WebSocket connected — subscribing to %d token group(s)", len(self.token_list))
        self._reconnect_attempts = 0
        self._ws.subscribe(self.correlation_id, self.mode, self.token_list)

    def _on_data(self, wsapp, message) -> None:
        self.on_tick(message)

    def _on_error(self, wsapp, error) -> None:
        logger.error("WebSocket error: %s", error)

    def _on_close(self, wsapp) -> None:
        logger.warning("WebSocket closed")
        if not self._stop:
            self._reconnect()

    def _reconnect(self) -> None:
        if self._reconnect_attempts >= MAX_RECONNECT_ATTEMPTS:
            logger.error("Max reconnect attempts (%d) reached — giving up", MAX_RECONNECT_ATTEMPTS)
            return

        self._reconnect_attempts += 1
        delay = RECONNECT_DELAY_SECONDS * self._reconnect_attempts
        logger.info("Reconnecting in %ds (attempt %d/%d)", delay, self._reconnect_attempts, MAX_RECONNECT_ATTEMPTS)
        time.sleep(delay)

        try:
            # A closed socket can mean the session itself expired, not just
            # a dropped connection — re-login to get a fresh auth/feed token
            # before reconnecting.
            self.session.login()
        except Exception:
            logger.exception("Re-login failed during reconnect")

        self.connect()

    def connect(self) -> None:
        """Connects and blocks, streaming ticks via on_tick until close()
        is called or the connection is dropped (subject to auto-reconnect).

        SmartWebSocketV2.connect() runs its own event loop and blocks the
        calling thread — call this from a dedicated thread if you need to
        do other work concurrently.
        """
        self._stop = False
        self._ws = self._build_socket()
        self._ws.connect()

    def close(self) -> None:
        self._stop = True
        if self._ws:
            self._ws.close_connection()

    def run_forever(self) -> None:
        """Alias for connect() — kept for readability at call sites."""
        self.connect()
