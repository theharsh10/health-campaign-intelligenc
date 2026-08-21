import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

from .market_data import MarketData

logger = logging.getLogger(__name__)


def simple_moving_average(values: List[float], period: int) -> List[Optional[float]]:
    """Returns an SMA series aligned with `values`. Entries before the
    window has accumulated `period` points are None.
    """
    if period < 1:
        raise ValueError("period must be >= 1")

    sma: List[Optional[float]] = [None] * len(values)
    running_sum = 0.0
    for i, value in enumerate(values):
        running_sum += value
        if i >= period:
            running_sum -= values[i - period]
        if i >= period - 1:
            sma[i] = running_sum / period
    return sma


def detect_crossover_signal(
    prev_fast: Optional[float],
    prev_slow: Optional[float],
    curr_fast: Optional[float],
    curr_slow: Optional[float],
    in_position: bool,
) -> str:
    """Pure crossover rule, shared by live trading and the backtester so
    both evaluate signals identically.

    - Fast SMA crosses above slow SMA while flat -> BUY (enter).
    - Fast SMA crosses below slow SMA while in a position -> SELL (exit).
    - Anything else -> HOLD.
    """
    if None in (prev_fast, prev_slow, curr_fast, curr_slow):
        return "HOLD"

    bullish_cross = prev_fast <= prev_slow and curr_fast > curr_slow
    bearish_cross = prev_fast >= prev_slow and curr_fast < curr_slow

    if bullish_cross and not in_position:
        return "BUY"
    if bearish_cross and in_position:
        return "SELL"
    return "HOLD"


def evaluate_stop_loss_take_profit(
    entry_price: Optional[float],
    low: float,
    high: float,
    stop_loss_pct: Optional[float] = None,
    take_profit_pct: Optional[float] = None,
) -> Optional[Tuple[float, str]]:
    """Checks whether price action in [low, high] breached a stop-loss or
    take-profit threshold measured from entry_price. Returns
    (exit_price, reason) if so, else None. Pure function, shared by live
    trading (called with low == high == current LTP) and the backtester
    (called with each candle's actual low/high).

    If both thresholds are crossed within the same bar, stop-loss takes
    priority — OHLC data alone can't tell us which happened first
    intrabar, so this is the conservative assumption.
    """
    if entry_price is None:
        return None

    if stop_loss_pct is not None:
        stop_price = entry_price * (1 - stop_loss_pct / 100)
        if low <= stop_price:
            return stop_price, "stop_loss"

    if take_profit_pct is not None:
        target_price = entry_price * (1 + take_profit_pct / 100)
        if high >= target_price:
            return target_price, "take_profit"

    return None


@dataclass
class SmaCrossoverStrategy:
    """Classic fast/slow SMA crossover on the traded instrument's own
    closing prices (the option contract itself, so signals line up with
    what main.py actually places orders on), with an optional
    percentage-based stop-loss/take-profit exit checked ahead of the
    crossover rule while in a position.

    `in_position` (and, once stop-loss/take-profit is configured,
    `entry_price`) must be tracked by the caller across calls — this
    class is stateless per call so it can be reused for a dry-run check,
    a live polling loop, or a backtest alike.
    """

    fast_period: int = 9
    slow_period: int = 21
    interval: str = "FIVE_MINUTE"
    lookback_days: int = 5
    stop_loss_pct: Optional[float] = None
    take_profit_pct: Optional[float] = None

    def __post_init__(self) -> None:
        if self.fast_period >= self.slow_period:
            raise ValueError("fast_period must be shorter than slow_period")
        if self.stop_loss_pct is not None and self.stop_loss_pct <= 0:
            raise ValueError("stop_loss_pct must be positive")
        if self.take_profit_pct is not None and self.take_profit_pct <= 0:
            raise ValueError("take_profit_pct must be positive")

    def evaluate(self, closes: List[float], in_position: bool = False) -> str:
        """Evaluates the crossover rule against a closing-price series,
        with no API calls — used directly by the backtester.
        """
        if len(closes) < self.slow_period + 1:
            logger.info(
                "Not enough candles (%d) for slow_period=%d — holding.",
                len(closes),
                self.slow_period,
            )
            return "HOLD"

        fast = simple_moving_average(closes, self.fast_period)
        slow = simple_moving_average(closes, self.slow_period)

        signal = detect_crossover_signal(fast[-2], slow[-2], fast[-1], slow[-1], in_position)
        logger.info(
            "SMA%d=%s SMA%d=%s (prev SMA%d=%s SMA%d=%s) -> %s",
            self.fast_period, fast[-1], self.slow_period, slow[-1],
            self.fast_period, fast[-2], self.slow_period, slow[-2],
            signal,
        )
        return signal

    def generate_signal(
        self,
        smart_api,
        option: dict,
        in_position: bool = False,
        entry_price: Optional[float] = None,
    ) -> str:
        market_data = MarketData(smart_api)

        if in_position and (self.stop_loss_pct is not None or self.take_profit_pct is not None):
            current_price = market_data.get_ltp(option["exch_seg"], option["symbol"], option["token"])
            hit = evaluate_stop_loss_take_profit(
                entry_price, current_price, current_price, self.stop_loss_pct, self.take_profit_pct
            )
            if hit is not None:
                _, reason = hit
                logger.info(
                    "%s triggered at LTP %.2f (entry %.2f)", reason, current_price, entry_price
                )
                return "SELL"

        to_date = datetime.now()
        from_date = to_date - timedelta(days=self.lookback_days)

        candles = market_data.get_historical_candles(
            exchange=option["exch_seg"],
            symbol_token=option["token"],
            interval=self.interval,
            from_date=from_date,
            to_date=to_date,
        )

        # Each candle is [timestamp, open, high, low, close, volume].
        closes = [candle[4] for candle in candles]
        return self.evaluate(closes, in_position=in_position)


def generate_signal(smart_api, option: dict, in_position: bool = False) -> str:
    """Function-form convenience wrapper around a default 9/21 crossover."""
    return SmaCrossoverStrategy().generate_signal(smart_api, option, in_position=in_position)
