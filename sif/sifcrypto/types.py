import datetime
from enum import Enum
from dataclasses import dataclass


class Currency(Enum):
    pass

class Exchange(Enum):
    pass

class Pair(Enum):
    pass

@dataclass
class Order:
    exchange: Exchange
    pair: Pair
    price: float
    amount: float # Positive for buy, negative for sell
    open: bool
    successful: bool
    time_placed: datetime.datetime
    time_fulfilled: datetime.datetime

@dataclass
class OrderBookEntry:
    price: float
    volume: float
