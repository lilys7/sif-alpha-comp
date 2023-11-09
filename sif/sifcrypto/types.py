from dataclasses import dataclass
from enum import Enum


class Exchange(Enum):
    BINANCEUS = 1

class Currency(Enum):
    USD = 1
    BTC = 2
    ETH = 3
    DOGE = 4

class Side(Enum):
    BUY = 1
    SELL = 2

@dataclass
class Pair:
    base: Currency
    quote: Currency

    def __hash__(self):
        return hash(tuple(self.__dict__.values))

class Order:
    """Doubly-linked list of orders. Positive price means buy, negative price means sell."""
    def __init__(self, price: float, volume: float):
        self.price: float = price
        self.volume: float = volume
        self.next: Order = None
        self.prev: Order = None
