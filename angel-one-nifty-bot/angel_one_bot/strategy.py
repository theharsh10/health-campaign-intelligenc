import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional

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


@dataclass
class SmaCrossoverStrategy:
    """Classic fast/slow SMA crossover on the traded instrument's own
    closing prices (the option contract itself, so signals line up with
    what main.py actually places orders on).

    `in_position` must be tracked by the caller across calls — this class
    is stateless per call so it can be reused for a dry-run check, a live
    polling loop, or a backtest alike.
    """

    fast_period: int = 9
    slow_period: int = 21
    interval: str = "FIVE_MINUTE"
    lookback_days: int = 5

    def __post_init__(self) -> None:
        if self.fast_period >= self.slow_period:
            raise ValueError("fast_period must be shorter than slow_period")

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

    def generate_signal(self, smart_api, option: dict, in_position: bool = False) -> str:
        market_data = MarketData(smart_api)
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
