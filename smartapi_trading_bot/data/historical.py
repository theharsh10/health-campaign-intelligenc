from datetime import datetime, timedelta

import pandas as pd

from monitoring.logger import get_logger

logger = get_logger()

INTERVAL_MAP = {
    "1min": "ONE_MINUTE",
    "5min": "FIVE_MINUTE",
    "15min": "FIFTEEN_MINUTE",
    "1day": "ONE_DAY",
}


def get_candles(api, exchange, token, interval, from_date, to_date):
    """
    Fetches historical OHLCV candles via SmartAPI and returns a DataFrame.

    interval: one of INTERVAL_MAP keys, e.g. "5min"
    from_date / to_date: datetime objects
    """
    params = {
        "exchange": exchange,
        "symboltoken": token,
        "interval": INTERVAL_MAP[interval],
        "fromdate": from_date.strftime("%Y-%m-%d %H:%M"),
        "todate": to_date.strftime("%Y-%m-%d %H:%M"),
    }

    response = api.getCandleData(params)
    if not response or not response.get("status"):
        logger.error("Historical data request failed: %s", response)
        raise RuntimeError(f"getCandleData failed: {response}")

    df = pd.DataFrame(
        response["data"], columns=["timestamp", "open", "high", "low", "close", "volume"]
    )
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    for col in ("open", "high", "low", "close", "volume"):
        df[col] = pd.to_numeric(df[col])

    return df


def get_recent_candles(api, exchange, token, interval="5min", lookback_days=5):
    to_date = datetime.now()
    from_date = to_date - timedelta(days=lookback_days)
    return get_candles(api, exchange, token, interval, from_date, to_date)
