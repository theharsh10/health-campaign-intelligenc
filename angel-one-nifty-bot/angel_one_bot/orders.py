import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class OrderRequest:
    trading_symbol: str
    symbol_token: str
    exchange: str
    transaction_type: str  # BUY / SELL
    quantity: int
    order_type: str = "MARKET"  # MARKET / LIMIT
    product_type: str = "INTRADAY"  # INTRADAY / DELIVERY / MARGIN
    price: float = 0
    variety: str = "NORMAL"


class OrderManager:
    def __init__(self, smart_api):
        self.smart_api = smart_api

    def place_order(self, order: OrderRequest) -> dict:
        payload = {
            "variety": order.variety,
            "tradingsymbol": order.trading_symbol,
            "symboltoken": order.symbol_token,
            "transactiontype": order.transaction_type,
            "exchange": order.exchange,
            "ordertype": order.order_type,
            "producttype": order.product_type,
            "duration": "DAY",
            "price": order.price,
            "quantity": order.quantity,
        }
        response = self.smart_api.placeOrder(payload)
        logger.info("Order placed: %s", response)
        return response

    def cancel_order(self, order_id: str, variety: str = "NORMAL") -> dict:
        return self.smart_api.cancelOrder(order_id, variety)

    def get_order_book(self) -> dict:
        return self.smart_api.orderBook()

    def get_positions(self) -> dict:
        return self.smart_api.position()

    def get_holdings(self) -> dict:
        return self.smart_api.holding()

    def get_open_position(self, trading_symbol: str) -> Optional[dict]:
        """Looks up the broker's live position record for a symbol, rather
        than assuming flat, so a restarted process picks up an
        already-open position (and its entry price) correctly.
        """
        response = self.get_positions()
        positions = (response or {}).get("data") or []
        for position in positions:
            if position.get("tradingsymbol") == trading_symbol and int(position.get("netqty", 0)) != 0:
                return position
        return None

    def has_open_position(self, trading_symbol: str) -> bool:
        return self.get_open_position(trading_symbol) is not None

    def get_position_entry_price(self, trading_symbol: str) -> Optional[float]:
        position = self.get_open_position(trading_symbol)
        if position is None:
            return None
        avg_price = position.get("avgnetprice") or position.get("netprice")
        return float(avg_price) if avg_price is not None else None
