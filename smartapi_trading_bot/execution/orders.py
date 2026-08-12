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

    # SmartConnect.placeOrder() returns the order ID as a plain string on
    # success, or None on failure — not a {"status": ...} envelope like
    # most other SmartAPI calls. Wrap it to match the paper-trading shape
    # so callers (order_status, main.py) can treat both the same way.
    order_id = api.placeOrder(order_params)
    logger.info("Order placed: %s -> orderid=%s", order_params, order_id)

    if not order_id:
        raise RuntimeError(f"Order placement failed: {order_params}")

    return {"status": True, "orderid": order_id, "paper": False, "params": order_params}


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
