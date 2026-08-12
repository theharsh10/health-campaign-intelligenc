import pandas as pd
import requests

import config
from monitoring.logger import get_logger

logger = get_logger()

_CACHE = {"df": None}


def load_instrument_master(force_refresh=False):
    """Downloads and caches the full Angel One instrument master as a DataFrame."""
    if _CACHE["df"] is not None and not force_refresh:
        return _CACHE["df"]

    logger.info("Downloading instrument master from %s", config.INSTRUMENT_MASTER_URL)
    response = requests.get(config.INSTRUMENT_MASTER_URL, timeout=30)
    response.raise_for_status()

    df = pd.DataFrame(response.json())
    df["strike"] = pd.to_numeric(df.get("strike"), errors="coerce")
    df["expiry"] = pd.to_datetime(df.get("expiry"), errors="coerce", format="%d%b%Y")

    _CACHE["df"] = df
    logger.info("Instrument master loaded: %d rows", len(df))
    return df


def get_underlying_token(df, symbol="NIFTY", exch_seg="NSE"):
    """Finds the token for the underlying index/stock, e.g. NIFTY spot."""
    match = df[
        (df["name"] == symbol)
        & (df["exch_seg"] == exch_seg)
        & (df["symbol"] == f"{symbol}-EQ" if exch_seg == "NSE" else True)
    ]
    if match.empty:
        # Index symbols (e.g. NIFTY 50) are listed differently from stocks
        match = df[(df["symbol"].str.upper() == symbol.upper()) & (df["exch_seg"] == exch_seg)]
    if match.empty:
        raise LookupError(f"No token found for {symbol} on {exch_seg}")
    return match.iloc[0]


def find_option(df, underlying, expiry, strike, option_type):
    """
    Looks up a single option contract.

    underlying: e.g. "NIFTY"
    expiry: datetime-like, matched against the instrument master's expiry column
    strike: float, e.g. 24550
    option_type: "CE" or "PE"
    """
    expiry = pd.to_datetime(expiry)
    result = df[
        (df["name"] == underlying)
        & (df["expiry"] == expiry)
        & (df["strike"] == strike)
        & (df["instrumenttype"] == "OPTIDX")
        & (df["symbol"].str.endswith(option_type))
    ]
    return result


def nearest_expiry(df, underlying):
    """Returns the closest upcoming expiry date for the given underlying's options."""
    expiries = df[(df["name"] == underlying) & (df["instrumenttype"] == "OPTIDX")]["expiry"]
    future = expiries[expiries >= pd.Timestamp.now().normalize()]
    if future.empty:
        raise LookupError(f"No upcoming expiry found for {underlying}")
    return future.min()


def atm_strike(spot_price, strike_step=50):
    return round(spot_price / strike_step) * strike_step
