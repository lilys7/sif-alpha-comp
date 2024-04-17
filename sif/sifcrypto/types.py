import datetime
from dataclasses import dataclass
from enum import Enum


class Exchange(Enum):
    BINANCEUS = 1


class Currency(Enum):
    USDT = 1
    BTC = 2
    ETH = 3
    DOGE = 4


class Side(Enum):
    BUY = 1
    SELL = 2


@dataclass(frozen=True)
class Pair:
    base: Currency
    quote: Currency


class Order:
    """Doubly-linked list of orders. Positive price means buy, negative price means sell."""

    def __init__(self, price: float, volume: float):
        self.price: float = price
        self.volume: float = volume
        self.matchable_volume: float = volume
        self.next: Order = None
        self.prev: Order = None


class PendingOrder:
    """User-submitted order. Only has price and volume. Not part of a linked list."""

    def __init__(self, price: float, volume: float):
        self.price: float = price
        self.volume: float = volume
        self.placed_at: datetime.datetime = None
