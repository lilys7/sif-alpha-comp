from abc import ABC, abstractmethod
from typing import Dict, List
from sif.sifcrypto.orderbook import OrderBook
from sif.sifcrypto.types import Currency, Exchange, Order, Pair


class AbstractCryptoAlpha(ABC):
    """Abstract definition of a crypto alpha trading strategy. Inherit this class to define a strategy. """
    def __init__(self, exchanges: List[Exchange], pairs: List[Pair]) -> None:
        self.exchanges: List[Exchange] = exchanges
        self.pairs: List[Pair] = pairs

    @abstractmethod
    def process_tick(
            self,
            buy_orders: Dict[Pair, Dict[Exchange, OrderBook]],
            sell_orders: Dict[Pair, Dict[Exchange, OrderBook]],
            pending_buy_orders: Dict[Pair, Dict[Exchange, List[Order]]],
            pending_sell_orders: Dict[Pair, Dict[Exchange, List[Order]]],
            holdings: Dict[Currency, float],
        ) -> (Dict[Pair, Dict[Exchange, List[Order]]], Dict[Pair, Dict[Exchange, List[Order]]]):
        """Returns (buy orders, sell orders)."""
        pass
