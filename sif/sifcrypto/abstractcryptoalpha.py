from abc import ABC
from typing import Dict, List, Tuple
from sif.sifcrypto.orderbook import OrderBook
from sif.sifcrypto.types import Exchange, Order, Pair


class AbstractCryptoAlpha(ABC):
    """Abstract definition of a crypto alpha trading strategy. Inherit this class to define a strategy. """
    def __init__(self, exchanges: List[Exchange], pairs: List[Pair]) -> None:
        self.exchanges: List[Exchange] = exchanges
        self.pairs: List[Pair] = pairs

    def process_tick(
            self,
            buy_orders: Dict[Pair, Dict[Exchange, OrderBook]],
            sell_orders: Dict[Pair, Dict[Exchange, OrderBook]]
        ) -> Dict[Pair, Dict[Exchange, List[Order]]]:
        raise NotImplementedError()
