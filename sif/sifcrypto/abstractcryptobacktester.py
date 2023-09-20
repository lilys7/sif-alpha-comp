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

    def add_alphas(self, alphas: List[AbstractCryptoAlpha]):
        pass

    def backtest(self):
        for order_book in self.order_books:
            order_book.update(None) # TODO: Clarify how we process updates
        for alpha in self.alphas:
            orders = alpha.process_tick()
            # Send orders to various order books and check order fulfillment
            # Process and record holdings updates

    def get_metrics(self):
        pass
