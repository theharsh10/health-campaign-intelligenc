import json
import logging
import time
from pathlib import Path
from typing import Optional

import requests

logger = logging.getLogger(__name__)

INSTRUMENT_MASTER_URL = "https://margincalculator.angelone.in/OpenAPI_File/files/OpenAPIScripMaster.json"
CACHE_PATH = Path(__file__).parent / ".cache" / "instrument_master.json"
CACHE_TTL_SECONDS = 24 * 60 * 60


def load_instrument_master(force_refresh: bool = False) -> list:
    """Downloads (and caches) Angel One's full instrument master list.

    This maps human-readable symbols (e.g. "NIFTY28AUG2025 24500 CE") to the
    numeric symbol tokens the trading/market-data APIs require.
    """
    if not force_refresh and CACHE_PATH.exists():
        age = time.time() - CACHE_PATH.stat().st_mtime
        if age < CACHE_TTL_SECONDS:
            with open(CACHE_PATH) as f:
                return json.load(f)

    response = requests.get(INSTRUMENT_MASTER_URL, timeout=30)
    response.raise_for_status()
    instruments = response.json()

    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE_PATH, "w") as f:
        json.dump(instruments, f)

    return instruments


def find_nifty_index_token(instruments: Optional[list] = None) -> dict:
    instruments = instruments if instruments is not None else load_instrument_master()
    for inst in instruments:
        if inst.get("symbol") == "NIFTY" and inst.get("exch_seg") == "NSE" and inst.get("instrumenttype") == "":
            return inst
    raise LookupError("NIFTY index instrument not found in instrument master")


def find_nifty_option_token(
    expiry: str, strike: float, option_type: str, instruments: Optional[list] = None
) -> dict:
    """Looks up the instrument record for a NIFTY option contract.

    expiry: Angel One date format, e.g. "28AUG2025"
    strike: e.g. 24500
    option_type: "CE" or "PE"
    """
    option_type = option_type.upper()
    if option_type not in ("CE", "PE"):
        raise ValueError("option_type must be 'CE' or 'PE'")

    instruments = instruments if instruments is not None else load_instrument_master()
    target_symbol = f"NIFTY{expiry}{int(strike)}{option_type}"

    for inst in instruments:
        if (
            inst.get("name") == "NIFTY"
            and inst.get("exch_seg") == "NFO"
            and inst.get("instrumenttype") == "OPTIDX"
            and inst.get("symbol") == target_symbol
        ):
            return inst

    raise LookupError(f"NIFTY option not found for {target_symbol}")
