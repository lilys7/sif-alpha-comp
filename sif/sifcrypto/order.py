from dataclasses import dataclass
from datetime import datetime
from sif.sifcrypto.types import Exchange, Pair


@dataclass
class Order:
    exchange: Exchange
    pair: Pair
    amount: float # Positive for buy, negative for sell
    open: bool
    successful: bool
    time_placed: datetime
    time_fulfilled: datetime
