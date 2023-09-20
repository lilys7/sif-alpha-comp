import datetime
from typing import List
from sif.sifcrypto.types import Exchange, Pair, OrderBookEntry
from sif.sifcrypto.abstractcryptoalpha import AbstractCryptoAlpha
from sif.sifcrypto.abstractorderbook import AbstractOrderBook


class AbstractCryptoBacktester():
    def __init__(
            self, start_datetime: datetime.datetime, end_datetime: datetime.datetime,
            exchanges: List[Exchange], pairs: List[Pair], delay: datetime.timedelta) -> None:
        self.start_datetime: datetime.datetime = start_datetime
        self.end_datetime: datetime.datetime = end_datetime
        self.exchanges: List[Exchange] = exchanges
        self.pairs: List[Pair] = pairs
        self.delay: datetime.timedelta = delay
        self.alphas: List[AbstractCryptoAlpha] = []
        self.order_books: List[AbstractOrderBook] = []

    def get_data(self):
        # TODO
        pass

    def init_order_books(self):
        # TODO
        pass

    def backtest(self):
        raise NotImplementedError()

    def get_metrics(self):
        raise NotImplementedError()
