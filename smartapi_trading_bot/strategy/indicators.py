import numpy as np
import pandas as pd


def ema(df, period, column="close"):
    return df[column].ewm(span=period, adjust=False).mean()


def rsi(df, period=14, column="close"):
    delta = df[column].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def vwap(df):
    typical_price = (df["high"] + df["low"] + df["close"]) / 3
    cumulative_pv = (typical_price * df["volume"]).cumsum()
    cumulative_vol = df["volume"].cumsum().replace(0, np.nan)
    return cumulative_pv / cumulative_vol


def atr(df, period=14):
    high_low = df["high"] - df["low"]
    high_close = (df["high"] - df["close"].shift()).abs()
    low_close = (df["low"] - df["close"].shift()).abs()
    true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    return true_range.ewm(alpha=1 / period, adjust=False).mean()


def supertrend(df, period=10, multiplier=3):
    """
    Returns a DataFrame with 'supertrend' (line value) and 'trend'
    (1 = bullish, -1 = bearish) columns.
    """
    hl2 = (df["high"] + df["low"]) / 2
    atr_val = atr(df, period)

    upper_band = hl2 + multiplier * atr_val
    lower_band = hl2 - multiplier * atr_val

    final_upper = upper_band.copy()
    final_lower = lower_band.copy()
    trend = pd.Series(1, index=df.index)
    st = pd.Series(0.0, index=df.index)

    for i in range(1, len(df)):
        if upper_band.iloc[i] < final_upper.iloc[i - 1] or df["close"].iloc[i - 1] > final_upper.iloc[i - 1]:
            final_upper.iloc[i] = upper_band.iloc[i]
        else:
            final_upper.iloc[i] = final_upper.iloc[i - 1]

        if lower_band.iloc[i] > final_lower.iloc[i - 1] or df["close"].iloc[i - 1] < final_lower.iloc[i - 1]:
            final_lower.iloc[i] = lower_band.iloc[i]
        else:
            final_lower.iloc[i] = final_lower.iloc[i - 1]

        if df["close"].iloc[i] > final_upper.iloc[i - 1]:
            trend.iloc[i] = 1
        elif df["close"].iloc[i] < final_lower.iloc[i - 1]:
            trend.iloc[i] = -1
        else:
            trend.iloc[i] = trend.iloc[i - 1]

        st.iloc[i] = final_lower.iloc[i] if trend.iloc[i] == 1 else final_upper.iloc[i]

    return pd.DataFrame({"supertrend": st, "trend": trend}, index=df.index)


def add_all_indicators(df):
    """Adds EMA9/EMA21, RSI14, VWAP and 3 Supertrends (10,3) (10,2) (10,1) to df."""
    out = df.copy()
    out["ema9"] = ema(out, 9)
    out["ema21"] = ema(out, 21)
    out["rsi14"] = rsi(out, 14)
    out["vwap"] = vwap(out)

    st1 = supertrend(out, period=10, multiplier=3)
    st2 = supertrend(out, period=10, multiplier=2)
    st3 = supertrend(out, period=10, multiplier=1)

    out["st1_trend"] = st1["trend"]
    out["st2_trend"] = st2["trend"]
    out["st3_trend"] = st3["trend"]

    return out
