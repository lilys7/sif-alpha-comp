from collections.abc import Iterable
from typing import Dict, List

from sif.sifcrypto.types import Order


class OrderBook(Iterable):
    """Order book to store either buy or sell orders.

    Buy orders will have positive price, and sell orders will have negative price.
    """

    def __init__(self, starting_orders: List[Order]) -> None:
        self.head: Order = Order(None, None)
        self.head.next = self.head.prev = self.head
        self.prices: Dict[float, Order] = {}
        # Sort and insert in descending order so every insert is O(1)
        starting_orders.sort(key=lambda o: o.price, reverse=True)
        for order in starting_orders:
            self.insert(order)
        self.curr = None  # For iterating

    def __len__(self):
        return len(self.prices)

    def __iter__(self):
        self.curr = self.head.next  # Start iterating at first element
        return self

    def __next__(self):
        if self.curr is None:
            self.curr = self.head.next
        if self.curr == self.head:
            raise StopIteration
        item = self.curr
        self.curr = self.curr.next
        return item

    def insert(self, order: Order) -> None:
        if order.volume == 0:
            self.delete(order.price)
        elif order.price in self.prices:
            # Update volume of existing price level
            self.update(order.price, order.volume)
        else:
            # doubly-linked list insert ordered by price
            curr = self.head.next
            while curr != self.head and curr.price > order.price:
                curr = curr.next
            curr.prev.next = order
            order.prev = curr.prev
            order.next = curr
            curr.prev = order
            self.prices[order.price] = order

    def delete(self, price: float) -> None:
        if price in self.prices:
            order = self.prices.pop(price)
            order.prev.next = order.next
            order.next.prev = order.prev

    def update(self, price: float, volume: float) -> None:
        if volume == 0:
            self.delete(price)
        else:
            order = self.prices[price]
            volume_diff = volume - order.volume
            order.matchable_volume = max(0, order.matchable_volume + volume_diff)
            order.volume = volume

    def get_best(self) -> Order:
        return self.head.next

    def match(self, order: Order) -> List[Order]:
        """Match assuming that we take the order price rather than the book price.
        This gives a conservative estimate on performance."""
        matching_orders = []
        remaining_volume = order.volume
        curr = self.head.next
        while curr != self.head and remaining_volume > 0:
            if curr.price >= -order.price:  # TODO: Check that this logic is correct
                volume = min(remaining_volume, order.volume)
                matching_orders.append(Order(order.price, volume))
                remaining_volume -= volume
        return matching_orders
