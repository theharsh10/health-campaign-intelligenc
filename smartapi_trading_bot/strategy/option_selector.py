from data.instruments import atm_strike, find_option, nearest_expiry


def select_option(instrument_df, underlying, spot_price, direction, strike_step=50, strike_offset=0):
    """
    Picks the option contract to trade given the current spot price and signal direction.

    direction: "CE" or "PE"
    strike_offset: 0 = ATM, +1 = one strike OTM in the trade direction, etc.
    """
    if direction not in ("CE", "PE"):
        raise ValueError("direction must be CE or PE")

    base_strike = atm_strike(spot_price, strike_step)
    if direction == "CE":
        strike = base_strike + strike_offset * strike_step
    else:
        strike = base_strike - strike_offset * strike_step

    expiry = nearest_expiry(instrument_df, underlying)
    matches = find_option(instrument_df, underlying, expiry, strike, direction)

    if matches.empty:
        raise LookupError(
            f"No contract found for {underlying} {strike} {direction} expiring {expiry.date()}"
        )

    contract = matches.iloc[0]
    return {
        "tradingsymbol": contract["symbol"],
        "token": contract["token"],
        "strike": strike,
        "expiry": expiry,
        "option_type": direction,
        "exchange": contract["exch_seg"],
    }
