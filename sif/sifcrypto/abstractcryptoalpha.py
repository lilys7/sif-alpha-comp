from abc import ABC, abstractmethod
from typing import Dict, List, Tuple

from sif.sifcrypto.orderbook import OrderBook
from sif.sifcrypto.types import Currency, Exchange, Pair, PendingOrder


class AbstractCryptoAlpha(ABC):
    """Abstract definition of a crypto alpha trading strategy. Inherit this class to define a strategy."""

    def __init__(self) -> None:
        """Set exchanges and pairs appropriately."""
        self.exchanges: List[Exchange] = None
        self.pairs: List[Pair] = None

    @abstractmethod
    def process_tick(
        self,
        buy_orders: Dict[Pair, Dict[Exchange, OrderBook]],
        sell_orders: Dict[Pair, Dict[Exchange, OrderBook]],
        pending_buy_orders: Dict[Pair, Dict[Exchange, List[PendingOrder]]],
        pending_sell_orders: Dict[Pair, Dict[Exchange, List[PendingOrder]]],
        holdings: Dict[Currency, float],
    ) -> Tuple[
        Dict[Pair, Dict[Exchange, List[PendingOrder]]],
        Dict[Pair, Dict[Exchange, List[PendingOrder]]],
    ]:
        """Returns (buy orders, sell orders)."""
        pass
