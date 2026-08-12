"""
Standalone market-data test — validates login, historical candles, and the
live WebSocket feed in isolation, with no orders placed anywhere.

This corresponds to the "NIFTY live price -> 1/5-minute candles" step in the
build order: run this and confirm real data flows before wiring the
indicator/signal engine on top of it.

Usage:
    python test_market_data.py [--seconds 20]
"""

import argparse
import threading
import time

from auth.login import AngelSession
from data.historical import get_recent_candles
from data.instruments import get_underlying_token, load_instrument_master
from data.websocket import EXCHANGE_TYPE, LTP_MODE, LiveFeed, to_rupees
from monitoring.logger import get_logger

logger = get_logger()

UNDERLYING = "NIFTY"
UNDERLYING_EXCHANGE = "NSE"


def print_candles(session, token):
    for interval, lookback_days in (("1min", 1), ("5min", 3)):
        print(f"\n--- {UNDERLYING} {interval} candles (last 5 of {lookback_days}d) ---")
        candles = get_recent_candles(
            session.api, UNDERLYING_EXCHANGE, token, interval=interval, lookback_days=lookback_days
        )
        print(candles.tail().to_string(index=False))


def stream_live_ticks(session, token, seconds):
    print(f"\n--- {UNDERLYING} live ticks for {seconds}s (Ctrl+C to stop early) ---")

    def on_tick(tick):
        ltp = tick.get("last_traded_price")
        if ltp is None:
            print(tick)
        else:
            print(f"token={tick.get('token')}  ltp={to_rupees(ltp):.2f}")

    feed = LiveFeed(session, on_tick)
    # NIFTY spot is a cash-market instrument on NSE.
    feed.subscribe(EXCHANGE_TYPE["NSE_CM"], [token], mode=LTP_MODE)

    ws_thread = threading.Thread(target=feed.connect, daemon=True)
    ws_thread.start()

    try:
        time.sleep(seconds)
    except KeyboardInterrupt:
        pass
    finally:
        feed.disconnect()
        ws_thread.join(timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=20, help="How long to stream live ticks")
    args = parser.parse_args()

    session = AngelSession().login()
    session.verify()

    try:
        instrument_df = load_instrument_master()
        underlying_row = get_underlying_token(instrument_df, UNDERLYING, UNDERLYING_EXCHANGE)
        print(f"\n{UNDERLYING} token={underlying_row['token']} symbol={underlying_row['symbol']}")

        print_candles(session, underlying_row["token"])
        stream_live_ticks(session, underlying_row["token"], args.seconds)
    finally:
        session.logout()


if __name__ == "__main__":
    main()
