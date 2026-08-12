"""
Angel One SmartAPI CE/PE automation bot.

Run flow per cycle:
  login -> instrument lookup -> historical candles -> indicators -> signal
  -> risk check -> option selection -> order -> order status -> DB log

Defaults to PAPER_TRADING=true (see .env). Do not flip to live trading
until you've validated the strategy over several paper sessions.
"""

import time
from datetime import datetime, time as dtime

import config
from auth.login import AngelSession
from data.historical import get_recent_candles
from data.instruments import get_underlying_token, load_instrument_master
from database import db
from execution.order_status import get_order_status, is_filled
from execution.orders import exit_order, place_order
from monitoring.logger import get_logger
from risk.risk_manager import RiskManager
from strategy.indicators import add_all_indicators
from strategy.option_selector import select_option
from strategy.signal import evaluate

logger = get_logger()

UNDERLYING = "NIFTY"
UNDERLYING_EXCHANGE = "NSE"
OPTION_EXCHANGE = "NFO"
LOT_SIZE = 75  # update to the current NIFTY lot size
SQUARE_OFF_TIME = dtime(15, 15)


def run_cycle(session, instrument_df, risk_manager):
    underlying_row = get_underlying_token(instrument_df, UNDERLYING, UNDERLYING_EXCHANGE)
    candles = get_recent_candles(
        session.api, UNDERLYING_EXCHANGE, underlying_row["token"], interval="5min"
    )
    if len(candles) < 30:
        logger.warning("Not enough candles yet (%d) — skipping cycle", len(candles))
        return

    enriched = add_all_indicators(candles)
    latest = enriched.iloc[-1]
    avg_volume = enriched["volume"].tail(20).mean()

    signal = evaluate(latest, avg_volume)
    db.log_signal(UNDERLYING, signal.direction, signal.score, signal.reasons)
    logger.info("Signal: %s score=%d (%s)", signal.direction, signal.score, signal.label())

    if signal.direction == "NONE" or signal.label() in ("NO_TRADE", "WEAK"):
        return

    spot_price = latest["close"]
    contract = select_option(instrument_df, UNDERLYING, spot_price, signal.direction)
    tradingsymbol = contract["tradingsymbol"]

    can_trade, reason = risk_manager.can_trade(tradingsymbol, signal.score)
    if not can_trade:
        logger.info("Trade skipped: %s", reason)
        return

    entry_price = spot_price  # replace with live option LTP in production
    stop_loss = entry_price * 0.90
    target = entry_price * 1.20
    quantity = risk_manager.position_size(entry_price, stop_loss, LOT_SIZE) or LOT_SIZE

    order = place_order(
        session.api,
        tradingsymbol,
        contract["token"],
        contract["exchange"],
        transaction_type="BUY",
        quantity=quantity,
    )
    status = get_order_status(session.api, order["orderid"])
    db.log_order(order["orderid"], tradingsymbol, "BUY", quantity, entry_price,
                 status.get("status"), order.get("paper", False))

    if not is_filled(status):
        logger.warning("Order not filled: %s", status)
        return

    trade_id = db.open_trade(tradingsymbol, signal.direction, entry_price, stop_loss, target, signal.score)
    risk_manager.open_position(tradingsymbol, {
        "trade_id": trade_id,
        "token": contract["token"],
        "exchange": contract["exchange"],
        "quantity": quantity,
        "entry_price": entry_price,
        "stop_loss": stop_loss,
        "target": target,
    })


def square_off_all(session, risk_manager):
    for tradingsymbol, pos in list(risk_manager.open_positions.items()):
        order = exit_order(session.api, tradingsymbol, pos["token"], pos["exchange"], pos["quantity"])
        status = get_order_status(session.api, order["orderid"])
        db.log_order(order["orderid"], tradingsymbol, "SELL", pos["quantity"], pos["entry_price"],
                     status.get("status"), order.get("paper", False))

        exit_price = pos["entry_price"]  # replace with live LTP in production
        pnl = (exit_price - pos["entry_price"]) * pos["quantity"]
        db.close_trade(pos["trade_id"], exit_price, pnl, "square_off")
        risk_manager.close_position(tradingsymbol, pnl)
        logger.info("Squared off %s, P&L=%.2f", tradingsymbol, pnl)


def main(poll_seconds=300):
    db.init_db()

    session = AngelSession().login()
    session.verify()

    instrument_df = load_instrument_master()
    risk_manager = RiskManager()

    logger.info("Bot started. PAPER_TRADING=%s", config.PAPER_TRADING)

    last_date = datetime.now().date()

    while True:
        now = datetime.now()

        if now.date() != last_date:
            risk_manager.reset_day()
            last_date = now.date()

        try:
            if now.time() >= SQUARE_OFF_TIME:
                square_off_all(session, risk_manager)
                break

            run_cycle(session, instrument_df, risk_manager)
        except Exception as exc:  # noqa: BLE001 — top-level loop must not crash the bot
            logger.exception("Cycle failed")
            db.log_error("run_cycle", exc)

        time.sleep(poll_seconds)

    session.logout()
    logger.info("Bot stopped")


if __name__ == "__main__":
    main()
