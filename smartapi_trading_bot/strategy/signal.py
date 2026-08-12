from dataclasses import dataclass, field


WEIGHTS = {
    "trend": 20,
    "ema": 15,
    "vwap": 15,
    "rsi": 10,
    "st1": 10,
    "st2": 10,
    "st3": 10,
    "volume": 5,
    "liquidity": 5,
}


@dataclass
class Signal:
    direction: str  # "CE", "PE" or "NONE"
    score: int
    reasons: list = field(default_factory=list)

    def label(self):
        if self.score < 50:
            return "NO_TRADE"
        if self.score < 70:
            return "WEAK"
        if self.score < 80:
            return "WATCH"
        if self.score < 90:
            return "STRONG"
        return "VERY_STRONG"


def evaluate(latest_row, avg_volume, min_score=70):
    """
    Scores the latest indicator row for a CE or PE candidate.
    latest_row must contain: close, ema9, ema21, vwap, rsi14,
    st1_trend, st2_trend, st3_trend, volume.
    """
    bullish_votes = sum(
        [
            latest_row["ema9"] > latest_row["ema21"],
            latest_row["close"] > latest_row["vwap"],
            latest_row["rsi14"] > 55,
            latest_row["st1_trend"] == 1,
            latest_row["st2_trend"] == 1,
            latest_row["st3_trend"] == 1,
        ]
    )
    bearish_votes = sum(
        [
            latest_row["ema9"] < latest_row["ema21"],
            latest_row["close"] < latest_row["vwap"],
            latest_row["rsi14"] < 45,
            latest_row["st1_trend"] == -1,
            latest_row["st2_trend"] == -1,
            latest_row["st3_trend"] == -1,
        ]
    )

    direction = "NONE"
    if bullish_votes >= 4 and bullish_votes > bearish_votes:
        direction = "CE"
    elif bearish_votes >= 4 and bearish_votes > bullish_votes:
        direction = "PE"

    if direction == "NONE":
        return Signal(direction="NONE", score=0, reasons=["No clear trend alignment"])

    bullish = direction == "CE"
    reasons = []
    score = 0

    trend_ok = latest_row["st1_trend"] == latest_row["st2_trend"] == latest_row["st3_trend"] == (1 if bullish else -1)
    if trend_ok:
        score += WEIGHTS["trend"]
        reasons.append("Supertrends aligned with trend")

    if (bullish and latest_row["ema9"] > latest_row["ema21"]) or (
        not bullish and latest_row["ema9"] < latest_row["ema21"]
    ):
        score += WEIGHTS["ema"]
        reasons.append("EMA9/EMA21 aligned")

    if (bullish and latest_row["close"] > latest_row["vwap"]) or (
        not bullish and latest_row["close"] < latest_row["vwap"]
    ):
        score += WEIGHTS["vwap"]
        reasons.append("Price aligned with VWAP")

    if (bullish and latest_row["rsi14"] > 55) or (not bullish and latest_row["rsi14"] < 45):
        score += WEIGHTS["rsi"]
        reasons.append(f"RSI {latest_row['rsi14']:.1f} supports {direction}")

    if latest_row["st1_trend"] == (1 if bullish else -1):
        score += WEIGHTS["st1"]
        reasons.append("Supertrend 1 aligned")
    if latest_row["st2_trend"] == (1 if bullish else -1):
        score += WEIGHTS["st2"]
        reasons.append("Supertrend 2 aligned")
    if latest_row["st3_trend"] == (1 if bullish else -1):
        score += WEIGHTS["st3"]
        reasons.append("Supertrend 3 aligned")

    if avg_volume and latest_row["volume"] > avg_volume:
        score += WEIGHTS["volume"]
        reasons.append("Volume above average")

    return Signal(direction=direction, score=score, reasons=reasons)
