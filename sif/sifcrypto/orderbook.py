from abc import ABC
from typing import List
from sif.sifcrypto.types import Currency, Exchange, Order, OrderBookEntry


class AbstractOrderBook(ABC):
    def __init__(self, exchange: Exchange, currency: Currency, starting_orders: List[OrderBookEntry]) -> None:
        self.exchange: Exchange = exchange
        self.currency: Currency = currency
        self.buy_orders: List[OrderBookEntry] = []
        self.sell_orders: List[OrderBookEntry] = []
        self.update(starting_orders)

    def did_order_execute(self, order: Order) -> bool:
        """Determines if an order would execute in the current order book.
        Does this by checking if there are orders in the order book on the
        opposite side of order that are at an equivalent or better price.

        Arguments:
            order: The order whose execution status we wish to check.
            
        Returns:
            Boolean representing if order would have executed.
        """
        # TODO: Change return value to Order because may not fulfill entire order
        if order.amount > 0:
            # Buy order
            remaining_quantity = order.amount
            for possible_matching_order in self.sell_orders:
                if possible_matching_order.price <= order.price:
                    pass
        else:
            # Sell order
            remaining_quantity = order.amount
            for possible_matching_order in self.buy_orders:
                pass

    def update(self, new_order_book: List[OrderBookEntry]) -> None:
        """Clears order books and populates them with the orders in
        new_order_book. Sorts orders by price. Buy orders are
        sorted by decreasing price, and sell orders are sorted by increasing
        price.        

        Arguments:
            new_order_book: List of orders to replace order book with.

        Returns:
            None
        """
        self.buy_orders = []
        self.sell_orders = []
        buy_orders = list(filter(lambda order: order.volume > 0, new_order_book))
        sell_orders = list(filter(lambda order: order.volume < 0, new_order_book))
        buy_orders.sort(reverse=True, key=lambda order: order.price)
        sell_orders.sort(reverse=False, key=lambda order: order.price)

    def process_tick(self, orders: List[Order], new_order_book: List[OrderBookEntry]) -> List[Order]:
        """Detects which orders would have executed and returns them.
        
        Arguments:
            orders: Orders placed by a user's alpha that we want to check the execution status of.
            new_order_book: List of orders to replace order book with.
            
        Returns:
            List of orders that executed in the new order book.
        """
        self.update(new_order_book)
        executed_orders = list(filter(lambda order: self.did_order_execute(order), orders))
        return executed_orders

