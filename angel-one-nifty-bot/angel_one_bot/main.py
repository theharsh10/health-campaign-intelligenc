import argparse
import logging

from .auth import AngelOneSession
from .config import Config
from .instruments import find_nifty_option_token
from .market_data import MarketData
from .orders import OrderManager, OrderRequest
from .strategy import generate_signal

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Angel One NIFTY CE/PE trading bot")
    parser.add_argument("--expiry", required=True, help="Option expiry, Angel One format e.g. 28AUG2025")
    parser.add_argument("--strike", required=True, type=float, help="Strike price, e.g. 24500")
    parser.add_argument("--option-type", required=True, choices=["CE", "PE"])
    parser.add_argument("--quantity", type=int, default=75, help="Order quantity (lot-size multiple)")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Place a real order. Without this flag the bot only logs the intended order (dry run).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = Config.from_env()

    session = AngelOneSession(config)
    session.login()

    try:
        option = find_nifty_option_token(args.expiry, args.strike, args.option_type)
        market_data = MarketData(session.smart_api)
        ltp = market_data.get_ltp(option["exch_seg"], option["symbol"], option["token"])
        logger.info("%s LTP: %.2f", option["symbol"], ltp)

        signal = generate_signal(session.smart_api, option)
        logger.info("Signal: %s", signal)

        if signal == "HOLD":
            logger.info("No action taken.")
            return

        order = OrderRequest(
            trading_symbol=option["symbol"],
            symbol_token=option["token"],
            exchange=option["exch_seg"],
            transaction_type=signal,
            quantity=args.quantity,
        )

        order_manager = OrderManager(session.smart_api)
        if args.live:
            response = order_manager.place_order(order)
            logger.info("Order response: %s", response)
        else:
            logger.info("DRY RUN (pass --live to place a real order) — would place: %s", order)
    finally:
        session.logout()


if __name__ == "__main__":
    main()
