import datetime
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class Exchange(Enum):
    pass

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

@dataclass
class Order:
    exchange: Exchange
    pair: Pair
    price: float
    volume: float
    side: Side
    open: bool
    successful: bool
    time_placed: datetime.datetime
    time_fulfilled: Optional[datetime.datetime]

@dataclass
class OrderFulfillment:
    parent_order: Order
    volume: float
    time_fulfilled: Optional[datetime.datetime]

@dataclass
class OrderBookEntry:
    price: float
    volume: float
    side: Side
