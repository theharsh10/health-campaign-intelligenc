import uuid

import config
from monitoring.logger import get_logger

logger = get_logger()


def place_order(api, tradingsymbol, symboltoken, exchange, transaction_type, quantity,
                 order_type="MARKET", product_type="INTRADAY", price=0):
    """
    Places a real or paper order depending on config.PAPER_TRADING.
    transaction_type: "BUY" or "SELL"
    Returns a dict with at least 'orderid' and 'status'.
    """
    order_params = {
        "variety": "NORMAL",
        "tradingsymbol": tradingsymbol,
        "symboltoken": symboltoken,
        "transactiontype": transaction_type,
        "exchange": exchange,
        "ordertype": order_type,
        "producttype": product_type,
        "duration": "DAY",
        "price": price,
        "quantity": quantity,
    }

    if config.PAPER_TRADING:
        order_id = f"PAPER-{uuid.uuid4().hex[:10]}"
        logger.info("[PAPER] Order created: %s", {**order_params, "orderid": order_id})
        return {"status": True, "orderid": order_id, "paper": True, "params": order_params}

    response = api.placeOrder(order_params)
    logger.info("Order placed: %s -> %s", order_params, response)

    if not response or not response.get("status"):
        raise RuntimeError(f"Order placement failed: {response}")

    return response


def exit_order(api, tradingsymbol, symboltoken, exchange, quantity, product_type="INTRADAY"):
    """Convenience wrapper to square off a position with a SELL market order."""
    return place_order(
        api,
        tradingsymbol,
        symboltoken,
        exchange,
        transaction_type="SELL",
        quantity=quantity,
        product_type=product_type,
    )
