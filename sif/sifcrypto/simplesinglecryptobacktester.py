import datetime
from typing import List
from sif.sifcrypto.types import Exchange, Pair, OrderBookEntry
from sif.sifcrypto.abstractcryptobacktester import AbstractCryptoBacktester
from sif.sifcrypto.abstractcryptoalpha import AbstractCryptoAlpha
from sif.sifcrypto.orderbook import OrderBook


class SimpleSingleCryptoBacktester(AbstractCryptoBacktester):
    """Orders are fulfilled if there is an order with matching price, opposite side and sufficient
    volume. Only one alpha can be tested at a time. In practicality, this matching is rudimentary
    because the orders we place would impact the market, but we choose not to simulate that in this
    backtester for simplicity."""
    def __init__(
            self, start_datetime: datetime.datetime, end_datetime: datetime.datetime,
            exchanges: List[Exchange], pairs: List[Pair], delay: datetime.timedelta) -> None:
        super().__init__(start_datetime, end_datetime, exchanges, pairs, delay)

    def set_alpha(self, alpha: AbstractCryptoAlpha):
        self.alphas = [alpha]

    def backtest(self):
        # TODO
        pass