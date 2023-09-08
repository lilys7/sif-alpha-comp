import datetime
from enum import Enum
from dataclasses import dataclass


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
    time_fulfilled: datetime.datetime

@dataclass
class OrderBookEntry:
    price: float
    volume: float
    side: Side
