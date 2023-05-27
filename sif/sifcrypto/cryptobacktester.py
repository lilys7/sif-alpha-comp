import datetime
from typing import List
from sif.sifcrypto.types import Exchange, Pair


class AbstractCryptoBacktester():
    def __init__(
            self, start_datetime: datetime.datetime, end_datetime: datetime.datetime,
            exchanges: List[Exchange], pairs: List[Pair], delay: datetime.timedelta) -> None:
        self.start_datetime: datetime.datetime = start_datetime
        self.end_datetime: datetime.datetime = end_datetime
        self.exchanges: list[Exchange] = exchanges
        self.pairs: List[Pair] = pairs
        self.delay: datetime.timedelta = delay

    def get_data(self):
        pass

    def backtest(self):
        pass

    def get_metrics(self):
        pass
