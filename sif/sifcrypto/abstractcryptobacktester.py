import datetime
from abc import ABC
from typing import List
from sif.sifcrypto.types import Exchange, Pair, OrderBookEntry
from sif.sifcrypto.abstractcryptoalpha import AbstractCryptoAlpha
from sif.sifcrypto.orderbook import OrderBook


class AbstractCryptoBacktester(ABC):
    def __init__(
            self, start_datetime: datetime.datetime, end_datetime: datetime.datetime,
            exchanges: List[Exchange], pairs: List[Pair], delay: datetime.timedelta) -> None:
        self.start_datetime: datetime.datetime = start_datetime
        self.end_datetime: datetime.datetime = end_datetime
        self.exchanges: List[Exchange] = exchanges
        self.pairs: List[Pair] = pairs
        self.delay: datetime.timedelta = delay
        self.alphas: List[AbstractCryptoAlpha] = []
        self.order_books: List[OrderBook] = []

    def get_data(self):
        # TODO
        pass

    def init_order_books(self):
        # TODO
        pass

    def get_metrics(self):
        # TODO
        pass

    def backtest(self):
        """This function must be implemented by a subclass."""
        raise NotImplementedError()
