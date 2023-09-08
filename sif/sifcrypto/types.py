import datetime
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class Currency(Enum):
    pass

class Exchange(Enum):
    pass

class Pair(Enum):
    pass

class Side(Enum):
    BUY = 1
    SELL = 2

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
