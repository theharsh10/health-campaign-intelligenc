import config
from monitoring.logger import get_logger

logger = get_logger()


class RiskManager:
    def __init__(self, max_daily_loss=None, max_trades_per_day=None, risk_per_trade=None):
        self.max_daily_loss = max_daily_loss or config.MAX_DAILY_LOSS
        self.max_trades_per_day = max_trades_per_day or config.MAX_TRADES_PER_DAY
        self.risk_per_trade = risk_per_trade or config.RISK_PER_TRADE

        self.trades_today = 0
        self.pnl_today = 0.0
        self.open_positions = {}

    def record_trade_result(self, pnl):
        self.trades_today += 1
        self.pnl_today += pnl

    def reset_day(self):
        self.trades_today = 0
        self.pnl_today = 0.0

    def can_trade(self, tradingsymbol, signal_score, min_score=70):
        if self.pnl_today <= -abs(self.max_daily_loss):
            return False, "Daily loss limit reached"

        if self.trades_today >= self.max_trades_per_day:
            return False, "Maximum trades per day reached"

        if tradingsymbol in self.open_positions:
            return False, f"Position already open in {tradingsymbol}"

        if signal_score < min_score:
            return False, f"Signal score {signal_score} below minimum {min_score}"

        return True, "OK"

    def position_size(self, entry_price, stop_loss_price, lot_size=1):
        risk_per_unit = abs(entry_price - stop_loss_price)
        if risk_per_unit <= 0:
            return 0
        max_units = int(self.risk_per_trade / risk_per_unit)
        lots = max(max_units // lot_size, 0)
        return lots * lot_size

    def open_position(self, tradingsymbol, details):
        self.open_positions[tradingsymbol] = details
        logger.info("Position opened: %s -> %s", tradingsymbol, details)

    def close_position(self, tradingsymbol, pnl):
        self.open_positions.pop(tradingsymbol, None)
        self.record_trade_result(pnl)
        logger.info("Position closed: %s, P&L=%.2f, day P&L=%.2f", tradingsymbol, pnl, self.pnl_today)
