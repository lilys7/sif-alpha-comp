from abc import ABC
from typing import List, Optional
from sif.sifcrypto.types import Exchange, Pair, Side, Order, OrderFulfillment, OrderBookEntry


class AbstractOrderBook(ABC):
    def __init__(self, exchange: Exchange, pair: Pair, starting_orders: List[OrderBookEntry]) -> None:
        self.exchange: Exchange = exchange
        self.pair: Pair = pair
        self.buy_orders: List[OrderBookEntry] = []
        self.sell_orders: List[OrderBookEntry] = []
        self.update(starting_orders)

    def fulfill_order(self, order: Order) -> (OrderFulfillment, Optional[Order]):
        """Determines if an order would execute in the current order book.
        Does this by checking if there are orders in the order book on the
        opposite side of order that are at an equivalent or better price.

        Arguments:
            order: The order whose execution status we wish to check.
            
        Returns:
            Fulfilled portion of the order, and the remaining portion of the order if applicable.
        """
        if order.side == Side.BUY:
            orders = self.sell_orders
            comp_function = lambda a, b: a <= b
        else:
            orders = self.buy_orders
            comp_function = lambda a, b: a >= b
        fulfilled_volume: float = 0
        # Sell orders are ordered in increasing price, and buy orders are ordered in decreasing price,
        # so the best orders to match with are first in the list
        for potential_matching_order in orders:
            if comp_function(potential_matching_order.price, order.price):
                fulfilled_volume += potential_matching_order.volume
                fulfilled_volume = min(fulfilled_volume, order.volume)
                if fulfilled_volume == order.volume:
                    break
        order_fulfillment = OrderFulfillment(order, fulfilled_volume, None) # TODO: Figure out time_fulfilled
        if fulfilled_volume < order.volume:
            # Order was not fully fulfilled
            order.volume -= fulfilled_volume
            return order_fulfillment, order
        return order_fulfillment, None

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
        self.buy_orders = [order for order in new_order_book if order.side == Side.BUY]
        self.sell_orders = [order for order in new_order_book if order.side == Side.SELL]
        self.buy_orders.sort(reverse=True, key=lambda order: order.price)
        self.sell_orders.sort(reverse=False, key=lambda order: order.price)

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
