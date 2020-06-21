from typing import List, Tuple, Union

import numpy as np
import pandas as pd

from configs import config
from configs.config import DataStruct, Date
from infrastructure.backtester import Backtester
from siftools import sif_utils as su
from siftools.abstractalpha import AbstractAlpha


class FullBacktester(Backtester):
    def __init__(self,
                 start_date: Date,
                 end_date: Date,
                 universe_rebalance_dates: List[Tuple[int, int]],
                 universe_size: int,
                 max_lookback: int
                 ):
        super(FullBacktester, self).__init__(start_date,
                                             end_date,
                                             universe_rebalance_dates,
                                             universe_size,
                                             max_lookback
                                             )
        self.data = self.get_data()

    def backtest(
        self, alpha: Union[AbstractAlpha, List[AbstractAlpha]]
    ) -> Tuple[Union[pd.Series, pd.DataFrame], pd.DataFrame]:
        raise NotImplementedError(
            'Class inheriting from FullBacktester must implement backtest method'
        )

    def get_data(self) -> DataStruct:
        pass


class FullSingleBacktester(FullBacktester):
    def backtest(self, alpha: AbstractAlpha) -> Tuple[pd.Series, pd.DataFrame]:
        raise NotImplementedError('Full Single Backtest has not yet been implemented.')


class FullMultipleBacktester(FullBacktester):
    def backtest(self, alpha: List[AbstractAlpha]) -> Tuple[pd.DataFrame, pd.DataFrame]:
        raise NotImplementedError('Full Multiple Backtest has not yet been implemented.')
