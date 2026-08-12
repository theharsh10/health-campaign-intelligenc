import json
import os
import time

import numpy as np
import pandas as pd
import requests

import config
from monitoring.logger import get_logger

logger = get_logger()

_CACHE = {"df": None}

# Angel One's OpenAPIScripMaster.json publishes "strike" scaled by 100
# (e.g. "1750000.000000" means a strike of 17500). This is the single
# place that scaling is corrected — everything downstream (option
# selection, ATM calculation, contract lookup) works in plain rupees.
STRIKE_SCALE = 100


def _cache_is_fresh(path, max_age_hours):
    if not os.path.exists(path):
        return False
    age_hours = (time.time() - os.path.getmtime(path)) / 3600
    return age_hours < max_age_hours


def _download_instruments():
    logger.info("Downloading instrument master from %s", config.INSTRUMENT_MASTER_URL)
    response = requests.get(config.INSTRUMENT_MASTER_URL, timeout=60)
    response.raise_for_status()
    data = response.json()

    os.makedirs(os.path.dirname(config.INSTRUMENT_CACHE_PATH), exist_ok=True)
    with open(config.INSTRUMENT_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)

    logger.info("Instrument master downloaded and cached: %d rows", len(data))
    return data


def load_instrument_master(force_refresh=False):
    """
    Loads the Angel One instrument master as a DataFrame.

    Uses a local on-disk cache (config.INSTRUMENT_CACHE_PATH) so the bot
    doesn't re-download the full instrument dump on every cycle — only
    when the cache is missing, older than INSTRUMENT_CACHE_MAX_AGE_HOURS,
    or force_refresh=True is passed.
    """
    if _CACHE["df"] is not None and not force_refresh:
        return _CACHE["df"]

    if force_refresh or not _cache_is_fresh(
        config.INSTRUMENT_CACHE_PATH, config.INSTRUMENT_CACHE_MAX_AGE_HOURS
    ):
        data = _download_instruments()
    else:
        logger.info("Using cached instrument master: %s", config.INSTRUMENT_CACHE_PATH)
        with open(config.INSTRUMENT_CACHE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)

    df = pd.DataFrame(data)
    df["strike"] = pd.to_numeric(df.get("strike"), errors="coerce") / STRIKE_SCALE
    df["expiry"] = pd.to_datetime(df.get("expiry"), errors="coerce", format="%d%b%Y")

    _CACHE["df"] = df
    logger.info("Instrument master loaded: %d rows", len(df))
    return df


# Index instruments are listed under a human display name rather than the
# short symbol traders use, e.g. NIFTY's spot row has symbol "Nifty 50",
# not "NIFTY". Stocks don't need this — their symbol is "<NAME>-EQ".
INDEX_DISPLAY_NAMES = {
    "NIFTY": "Nifty 50",
    "BANKNIFTY": "Nifty Bank",
    "FINNIFTY": "Nifty Fin Service",
}


def get_underlying_token(df, symbol="NIFTY", exch_seg="NSE"):
    """Finds the token for the underlying index/stock, e.g. NIFTY spot."""
    if symbol.upper() in INDEX_DISPLAY_NAMES:
        display_name = INDEX_DISPLAY_NAMES[symbol.upper()]
        match = df[(df["symbol"].str.lower() == display_name.lower()) & (df["exch_seg"] == exch_seg)]
        if not match.empty:
            return match.iloc[0]

    match = df[
        (df["name"] == symbol)
        & (df["exch_seg"] == exch_seg)
        & (df["symbol"] == f"{symbol}-EQ")
    ]
    if match.empty:
        match = df[(df["symbol"].str.upper() == symbol.upper()) & (df["exch_seg"] == exch_seg)]
    if match.empty:
        raise LookupError(
            f"No token found for {symbol} on {exch_seg}. Inspect the instrument "
            f"master directly (df[df['name'].str.contains('{symbol}', case=False)]) "
            "to find the correct symbol — Angel One's naming for indices varies."
        )
    return match.iloc[0]


def find_option(df, underlying, expiry, strike, option_type):
    """
    Looks up a single option contract.

    underlying: e.g. "NIFTY"
    expiry: datetime-like, matched against the instrument master's expiry column
    strike: float, in plain rupees, e.g. 24550
    option_type: "CE" or "PE"
    """
    expiry = pd.to_datetime(expiry)
    result = df[
        (df["name"] == underlying)
        & (df["expiry"] == expiry)
        & np.isclose(df["strike"], strike, atol=0.01)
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
