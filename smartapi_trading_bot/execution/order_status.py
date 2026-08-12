import config
from monitoring.logger import get_logger

logger = get_logger()


def get_order_status(api, order_id, paper_order=None):
    """
    Confirms whether an order actually executed. placeOrder() returning
    an order_id does NOT mean the order filled — this must be checked
    explicitly before treating a position as open.
    """
    if config.PAPER_TRADING:
        # Paper orders are simulated as filled immediately.
        return {"orderid": order_id, "status": "complete", "paper": True}

    book = api.orderBook()
    if not book or not book.get("status"):
        raise RuntimeError(f"Could not fetch order book: {book}")

    for order in book["data"] or []:
        if order.get("orderid") == order_id:
            return order

    logger.warning("Order %s not found in order book", order_id)
    return {"orderid": order_id, "status": "not_found"}


def is_filled(order_status):
    return order_status.get("status", "").lower() in ("complete", "filled")
