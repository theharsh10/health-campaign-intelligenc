import logging

logger = logging.getLogger(__name__)


def generate_signal(smart_api, option: dict) -> str:
    """Placeholder signal generator — returns "BUY", "SELL", or "HOLD".

    Replace this with real technical/fundamental analysis before trading
    with real money. Returning "HOLD" is the safe default so the bot never
    places an order until a real strategy is wired in.
    """
    logger.warning("generate_signal() is a placeholder — implement real strategy logic before going live.")
    return "HOLD"
