import argparse
import logging
import time
from typing import Optional, Tuple

from .auth import AngelOneSession
from .config import Config
from .instruments import find_nifty_option_token
from .market_data import MarketData
from .orders import OrderManager, OrderRequest
from .strategy import SmaCrossoverStrategy

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Angel One NIFTY CE/PE trading bot")
    parser.add_argument("--expiry", required=True, help="Option expiry, Angel One format e.g. 28AUG2025")
    parser.add_argument("--strike", required=True, type=float, help="Strike price, e.g. 24500")
    parser.add_argument("--option-type", required=True, choices=["CE", "PE"])
    parser.add_argument("--quantity", type=int, default=75, help="Order quantity (lot-size multiple)")
    parser.add_argument("--fast-period", type=int, default=9, help="Fast SMA period")
    parser.add_argument("--slow-period", type=int, default=21, help="Slow SMA period")
    parser.add_argument("--interval", default="FIVE_MINUTE", help="Candle interval, e.g. ONE_MINUTE, FIVE_MINUTE")
    parser.add_argument("--stop-loss-pct", type=float, default=None, help="Exit if price falls this %% from entry")
    parser.add_argument("--take-profit-pct", type=float, default=None, help="Exit if price rises this %% from entry")
    parser.add_argument("--loop", action="store_true", help="Keep polling for crossovers instead of checking once")
    parser.add_argument("--poll-seconds", type=int, default=300, help="Seconds between checks in --loop mode")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Place real orders. Without this flag the bot only logs intended orders (dry run).",
    )
    return parser.parse_args()


def run_once(
    strategy: SmaCrossoverStrategy,
    market_data: MarketData,
    order_manager: OrderManager,
    option: dict,
    quantity: int,
    live: bool,
    in_position: bool,
    entry_price: Optional[float],
) -> Tuple[bool, Optional[float]]:
    """Checks for a signal and, if actionable, places (or logs) an order.
    Returns (in_position, entry_price) to carry into the next check.
    """
    signal = strategy.generate_signal(
        market_data.smart_api, option, in_position=in_position, entry_price=entry_price
    )
    logger.info("Signal: %s (in_position=%s, entry_price=%s)", signal, in_position, entry_price)

    if signal == "HOLD":
        return in_position, entry_price

    order = OrderRequest(
        trading_symbol=option["symbol"],
        symbol_token=option["token"],
        exchange=option["exch_seg"],
        transaction_type=signal,  # "BUY" to enter, "SELL" to exit (crossover, stop-loss, or take-profit)
        quantity=quantity,
    )

    if live:
        response = order_manager.place_order(order)
        logger.info("Order response: %s", response)
    else:
        logger.info("DRY RUN (pass --live to place a real order) — would place: %s", order)

    if signal == "BUY":
        current_price = market_data.get_ltp(option["exch_seg"], option["symbol"], option["token"])
        return True, current_price
    return False, None


def main() -> None:
    args = parse_args()
    config = Config.from_env()

    session = AngelOneSession(config)
    session.login()

    try:
        option = find_nifty_option_token(args.expiry, args.strike, args.option_type)
        strategy = SmaCrossoverStrategy(
            fast_period=args.fast_period,
            slow_period=args.slow_period,
            interval=args.interval,
            stop_loss_pct=args.stop_loss_pct,
            take_profit_pct=args.take_profit_pct,
        )
        market_data = MarketData(session.smart_api)
        order_manager = OrderManager(session.smart_api)

        in_position = order_manager.has_open_position(option["symbol"])
        entry_price = order_manager.get_position_entry_price(option["symbol"]) if in_position else None
        logger.info(
            "Starting position state for %s: in_position=%s entry_price=%s",
            option["symbol"],
            in_position,
            entry_price,
        )

        if args.loop:
            logger.info(
                "Polling %s every %ds for a %d/%d SMA crossover on %s (SL=%s%% TP=%s%%)",
                args.interval,
                args.poll_seconds,
                args.fast_period,
                args.slow_period,
                option["symbol"],
                args.stop_loss_pct,
                args.take_profit_pct,
            )
            while True:
                in_position, entry_price = run_once(
                    strategy,
                    market_data,
                    order_manager,
                    option,
                    args.quantity,
                    args.live,
                    in_position,
                    entry_price,
                )
                time.sleep(args.poll_seconds)
        else:
            run_once(
                strategy, market_data, order_manager, option, args.quantity, args.live, in_position, entry_price
            )
    finally:
        session.logout()


if __name__ == "__main__":
    main()
