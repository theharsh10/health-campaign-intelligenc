import argparse
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

from .strategy import detect_crossover_signal, simple_moving_average

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@dataclass
class Trade:
    entry_time: str
    entry_price: float
    exit_time: str
    exit_price: float
    quantity: int

    @property
    def pnl(self) -> float:
        return (self.exit_price - self.entry_price) * self.quantity


@dataclass
class BacktestResult:
    trades: List[Trade] = field(default_factory=list)

    @property
    def num_trades(self) -> int:
        return len(self.trades)

    @property
    def total_pnl(self) -> float:
        return sum(t.pnl for t in self.trades)

    @property
    def win_rate(self) -> float:
        if not self.trades:
            return 0.0
        wins = sum(1 for t in self.trades if t.pnl > 0)
        return wins / len(self.trades) * 100

    @property
    def max_drawdown(self) -> float:
        """Largest peak-to-trough drop in cumulative P&L across trades."""
        equity = 0.0
        peak = 0.0
        max_dd = 0.0
        for t in self.trades:
            equity += t.pnl
            peak = max(peak, equity)
            max_dd = min(max_dd, equity - peak)
        return max_dd

    def summary(self) -> str:
        avg_pnl = self.total_pnl / self.num_trades if self.num_trades else 0.0
        return (
            f"Trades: {self.num_trades} | Win rate: {self.win_rate:.1f}% | "
            f"Total P&L: {self.total_pnl:.2f} | Avg P&L/trade: {avg_pnl:.2f} | "
            f"Max drawdown: {self.max_drawdown:.2f}"
        )


def run_backtest(
    candles: list,
    fast_period: int = 9,
    slow_period: int = 21,
    quantity: int = 1,
) -> BacktestResult:
    """Walks candle-by-candle applying the exact same crossover rule as
    live trading (strategy.detect_crossover_signal) and simulates
    entering/exiting at the crossover bar's close price.

    candles: list of [timestamp, open, high, low, close, volume], as
    returned by MarketData.get_historical_candles(). No slippage, fees,
    or margin are modeled — this estimates strategy behavior, not
    realized returns.
    """
    if fast_period >= slow_period:
        raise ValueError("fast_period must be shorter than slow_period")
    if quantity <= 0:
        raise ValueError("quantity must be positive")

    timestamps = [c[0] for c in candles]
    closes = [c[4] for c in candles]

    fast = simple_moving_average(closes, fast_period)
    slow = simple_moving_average(closes, slow_period)

    result = BacktestResult()
    in_position = False
    entry_time: Optional[str] = None
    entry_price: Optional[float] = None

    for i in range(1, len(closes)):
        signal = detect_crossover_signal(fast[i - 1], slow[i - 1], fast[i], slow[i], in_position)

        if signal == "BUY":
            in_position = True
            entry_time = timestamps[i]
            entry_price = closes[i]
        elif signal == "SELL" and entry_price is not None:
            result.trades.append(
                Trade(
                    entry_time=entry_time,
                    entry_price=entry_price,
                    exit_time=timestamps[i],
                    exit_price=closes[i],
                    quantity=quantity,
                )
            )
            in_position = False
            entry_time = None
            entry_price = None

    # Mark-to-close any still-open position at the last candle instead of
    # silently dropping it, so the report reflects the full run.
    if in_position and entry_price is not None:
        result.trades.append(
            Trade(
                entry_time=entry_time,
                entry_price=entry_price,
                exit_time=timestamps[-1],
                exit_price=closes[-1],
                quantity=quantity,
            )
        )

    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Backtest the NIFTY CE/PE SMA crossover strategy")
    parser.add_argument("--expiry", required=True, help="Option expiry, Angel One format e.g. 28AUG2025")
    parser.add_argument("--strike", required=True, type=float, help="Strike price, e.g. 24500")
    parser.add_argument("--option-type", required=True, choices=["CE", "PE"])
    parser.add_argument("--from-date", required=True, help="YYYY-MM-DD")
    parser.add_argument("--to-date", required=True, help="YYYY-MM-DD")
    parser.add_argument("--interval", default="FIVE_MINUTE", help="e.g. ONE_MINUTE, FIVE_MINUTE, ONE_DAY")
    parser.add_argument("--fast-period", type=int, default=9)
    parser.add_argument("--slow-period", type=int, default=21)
    parser.add_argument("--quantity", type=int, default=75)
    return parser.parse_args()


def main() -> None:
    # Imported here, not at module level, so the pure run_backtest() engine
    # above stays usable/testable without the live-trading SDK installed.
    from .auth import AngelOneSession
    from .config import Config
    from .instruments import find_nifty_option_token
    from .market_data import MarketData

    args = parse_args()
    config = Config.from_env()

    session = AngelOneSession(config)
    session.login()

    try:
        option = find_nifty_option_token(args.expiry, args.strike, args.option_type)
        market_data = MarketData(session.smart_api)

        from_date = datetime.strptime(args.from_date, "%Y-%m-%d")
        to_date = datetime.strptime(args.to_date, "%Y-%m-%d")

        candles = market_data.get_historical_candles(
            exchange=option["exch_seg"],
            symbol_token=option["token"],
            interval=args.interval,
            from_date=from_date,
            to_date=to_date,
        )
        logger.info("Fetched %d candles for %s", len(candles), option["symbol"])

        result = run_backtest(candles, args.fast_period, args.slow_period, args.quantity)
        logger.info(result.summary())
        for trade in result.trades:
            logger.info(
                "  %s @ %.2f -> %s @ %.2f | P&L: %.2f",
                trade.entry_time,
                trade.entry_price,
                trade.exit_time,
                trade.exit_price,
                trade.pnl,
            )
    finally:
        session.logout()


if __name__ == "__main__":
    main()
