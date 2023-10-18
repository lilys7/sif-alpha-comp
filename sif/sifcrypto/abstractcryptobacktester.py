import datetime
from abc import ABC
from typing import Dict, List
from sif.sifcrypto.types import Currency, Exchange, Pair, OrderBookEntry
from sif.sifcrypto.abstractcryptoalpha import AbstractCryptoAlpha
from sif.sifcrypto.orderbook import OrderBook


class AbstractCryptoBacktester(ABC):
    def __init__(
            self, start_datetime: datetime.datetime, end_datetime: datetime.datetime,
            exchanges: List[Exchange], pairs: List[Pair], delay: datetime.timedelta,
            holdings: Dict[Currency, float]) -> None:
        self.start_datetime: datetime.datetime = start_datetime
        self.end_datetime: datetime.datetime = end_datetime
        self.exchanges: List[Exchange] = exchanges
        self.pairs: List[Pair] = pairs
        self.delay: datetime.timedelta = delay
        self.holdings: Dict[Currency, float] = holdings
        self.alphas: List[AbstractCryptoAlpha] = []
        self.order_books: List[OrderBook] = []
        self.verify_holdings(self.holdings)

    def verify_holdings(self):
        """Verifies that no holdings are negative. We do not allow our alphas to take short positions."""
        non_negative = [v >= 0 for v in self.holdings.values()]
        if False in non_negative:
            raise ValueError('Holdings cannot be negative')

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
