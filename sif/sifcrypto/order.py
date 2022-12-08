from dataclasses import dataclass
from datetime import datetime
from sif.sifcrypto.types import Exchange, Pair, Side


@dataclass
class Order:
    exchange: Exchange
    pair: Pair
    side: Side
    amount: float
    open: bool
    successful: bool
    time_placed: datetime
    time_fulfilled: datetime
