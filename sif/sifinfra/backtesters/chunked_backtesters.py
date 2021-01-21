import multiprocessing as mp
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from tqdm import tqdm

from sif.configs import config
<<<<<<< HEAD:sif/infrastructure/backtesters/chunked_backtesters.py
from sif.configs.config import DataStruct, Date
from sif.infrastructure.backtesters.abstractbacktester import \
=======
from sif.configs.config import MBT_RESULT, SBT_RESULT, DataStruct, Date
from sif.sifinfra.backtesters.abstractbacktester import \
>>>>>>> ryan/hyperopt:sif/sifinfra/backtesters/chunked_backtesters.py
    AbstractBacktester
from sif.siftools import sif_utils as su
from sif.siftools.abstractalpha import AbstractAlpha


class ChunkedBacktester(AbstractBacktester, ABC):
    def __init__(
            self,
            start_date: Date,
            end_date: Date,
            universe_rebalance_dates: List[Tuple[int, int]],
            max_lookback: int,
            delay: int = 1,
            data_reload_freq: int = 252,
            local_data: Optional[Any] = None
    ):
        super(ChunkedBacktester, self).__init__(
            start_date, end_date, universe_rebalance_dates, max_lookback, delay, local_data=local_data
        )

        self.data_reload_freq = data_reload_freq
        self.chunk_start = None
        self.chunk_end = None

    @property
    def settings(self) -> Dict[str, Any]:
        """Creates a dictionary with the current backtester's environment settings. Matches keyword
        argument naming schema

        Returns:
            Dictionary of settings and their values
        """
        settings = {'start_date': self.start_date,
                    'end_date': self.end_date,
                    'universe_rebalance_dates': self.universe_rebalance_dates,
                    'max_lookback': self.max_lookback,
                    'data_reload_freq': self.data_reload_freq}
        return settings

    @staticmethod
    def get_data_chunk(
            factors: Optional[List[str]] = None,
            tickers: Optional[List[str]] = None,
            start_date: Optional[Date] = None,
            end_date: Optional[Date] = None,
    ) -> DataStruct:
        """Return a dictionary keyed by factor with data from start to end_date

        Args:
            factors: list of factors to pull from database
            tickers: list of tickers to pull data for
            start_date: beginning of date range to pull data
            end_date: end of date range to pull data
        Returns:
            dictionary keyed by factor in factor list with dataframe of data as values
        """
        # Split factors into fundamental factors and equity factors
        if factors is not None:
            fund_factors = list(set(config.table_columns['fundamental']).intersection(factors))
            equity_factors = list(set(config.table_columns['equity']).intersection(factors))
            metadata_factors = list(set(config.table_columns['metadata']).intersection(factors))
        else:
            fund_factors = None
            equity_factors = None
            metadata_factors = None

        # Get equity data
        equity_data = su.get_equity_data(tickers, start_date, end_date, equity_factors)

        # Get fundamental data and resample index to be every trading day
        fund_data = su.get_fundamental_filled(tickers, start_date, end_date, fund_factors)

        # Might not need to get_trading_days each time
        fund_data = su.resample_index_dict(fund_data, su.get_trading_days(start_date, end_date))

        # Get metadata
        metadata = su.get_metadata(tickers, metadata_factors)
        metadata.index = metadata['ticker']  # make the ticker the index for the metadata
        metadata.drop('ticker', axis=1, inplace=True)

        data = {}
        data.update(fund_data)
        data.update(equity_data)
        data.update(metadata)

        # TODO: make sure 'close' is pulled as one of the factors
        data['ret'] = data['close'].pct_change()  # compute returns to use later

        return data

    def chunk_end_date(self, start_date: Date) -> Date:
        """Returns end_date of chunk

        :param start_date: start date of chunk
        :return: trading date of end of chunk
        """
        end_date = su.trading_days_to_date(
            start_date, self.data_reload_freq + self.max_lookback + self.delay, lookback=False
        )

        # Check calculated end does not exceed backtester end_date
        if end_date > self.end_date:
            return self.end_date
        return end_date

    def append_next_data_chunk(
            self, all_data: DataStruct, day: Date, tickers: Optional[List[str]] = None
    ) -> DataStruct:
        """Gets next data chunk and appends onto existing data dropping old unneeded data

        :param all_data: data dictionary with all tickers
        :param day:
        :param tickers:
        :return:
        """
        # new chunk start and end dates
        new_chunk_start = su.trading_days_to_date(
            self.chunk_start, self.data_reload_freq, lookback=False
        )
        new_chunk_end = self.chunk_end_date(new_chunk_start)

        # Querying new data from today until new chunk_end
        new_data = self.get_data_chunk(list(all_data.keys()), tickers, day, new_chunk_end)

        # Append new data onto current data
        for factor, df in all_data.items():
            if factor in config.table_columns['metadata']:
                all_data[factor] = new_data[factor]
            else:
                all_data[factor] = all_data[factor].loc[new_chunk_start:].append(new_data[factor])

        self.chunk_start = new_chunk_start
        self.chunk_end = new_chunk_end
        return all_data

    @abstractmethod
    def backtest(
            self, alpha: Union[AbstractAlpha, List[AbstractAlpha]]
    ) -> Union[SBT_RESULT, MBT_RESULT]:
        raise NotImplementedError(
            'Class inheriting from ChunkedBacktester must implement backtest method'
        )


class ChunkedSingleBacktester(ChunkedBacktester):
    def backtest(
            self, alpha: AbstractAlpha, progress_bar: bool = True
    ) -> SBT_RESULT:
        """Computes holdings and returns for alpha

        :param alpha: alpha object (subclass of abstractalpha) that will be backtested
        :param progress_bar: Default True, if False, progress bar (tqdm) will not be output for
                             completion of alpha computations
        :return: dataframe of holdings, series of returns
        """

        # Get initial universe
        remaining_rebalance_dates = list(self.all_rebalance_dates).copy()
        initial_rebalance_day = remaining_rebalance_dates.pop(0)
        universes = self.get_universes(alpha.universe_size)
        universe = universes.loc[initial_rebalance_day]
        unique_tickers = list(np.unique(universes.values.flatten()))

        # Load initial chunk
        self.chunk_start = su.trading_days_to_date(
            self.start_date, self.max_lookback + self.delay, lookback=True
        )
        self.chunk_end = self.chunk_end_date(self.chunk_start)
        all_data = self.get_data_chunk(
            alpha.factor_list, unique_tickers, self.chunk_start, self.chunk_end
        )
        alpha_data = AbstractBacktester.partition_universe(all_data, universe, alpha.factor_list)

        holdings_df = pd.DataFrame(index=self.trading_days, columns=unique_tickers)
        returns = pd.Series(index=self.trading_days, dtype=np.float64)
        # Run backtest
        for i, day in tqdm(enumerate(self.trading_days), disable=not progress_bar):
            print(self.trading_days[i])
            # Load new chunk and append
            if day > self.chunk_end:
                # Append on new data chunk to all_data
                all_data = self.append_next_data_chunk(all_data, day, unique_tickers)

                # filter new updated all_data down to just include universe tickers.
                alpha_data = AbstractBacktester.partition_universe(
                    all_data, universe, alpha.factor_list
                )

            # Rebalance
            if len(remaining_rebalance_dates) > 0 and day >= remaining_rebalance_dates[0]:
                while len(remaining_rebalance_dates) > 0 and day >= remaining_rebalance_dates[0]:
                    rebalance_day = remaining_rebalance_dates.pop(0)
                universe = universes.loc[rebalance_day]
                alpha_data = AbstractBacktester.partition_universe(
                    all_data, universe, alpha.factor_list
                )

            # Filter down to daily data and compute holdings for the day
            day_index = all_data['ret'].index.get_loc(day)
            daily_data = AbstractBacktester.partition_daily(alpha_data, day_index, alpha.lookback, self.delay)
            holdings = alpha.generate_day(alpha.lookback, daily_data)

            return_data = all_data['ret'][universe].loc[day].values
            ret = np.nansum((return_data * holdings))
            holdings_df.loc[day, universe] = holdings
            returns.loc[day] = ret

        return returns, holdings_df


class ChunkedMultipleBacktester(ChunkedBacktester):
    def _mp_backtest(self, bt_input):
        day_index, alpha, data, lookback = bt_input
        daily_data = AbstractBacktester.partition_daily(data, day_index, lookback, self.delay)
        holdings = alpha.generate_day(lookback - 1, daily_data)
        return holdings

    def backtest(
            self,
            alpha: List[AbstractAlpha],
            progress_bar: bool = True,
            names: Optional[List[str]] = None,
            processes: int = 0
    ) -> MBT_RESULT:
        """Computes holdings and returns for list of alphas

        Args:
            alpha: list of alpha instances for holdings computation
            progress_bar: Default True, if False, progress bar (tqdm) will not be output for
                          completion of alpha computations
            names: names to label returns for alpha instances
            processes: number of CPUs to use for multiprocessing, if None, does not use
                       multiprocessing. Default 0, uses all availble CPUs

        Returns:
            returns and holdings for the given alpha instances over the environment's time range
        """
        if names is None:
            # Get names from attribute of alpha instances
            names = [a.name for a in alpha]
            # If instance names are not unique, fail safe to range
            if len(set(names)) != len(names):
                names = list(range(len(alpha)))
        else:
            if len(set(names)) != len(alpha):
                raise AttributeError("Length of given alpha names does not match number of alphas "
                                     "or names are not unique")

        # Get initial universe
        remaining_rebalance_dates = list(self.all_rebalance_dates).copy()
        initial_rebalance_day = remaining_rebalance_dates.pop(0)
        universe_sizes = [curr.universe_size for curr in alpha]
        biggest_size_idx = np.array(universe_sizes).argmax()
        universes = [self.get_universes(size) for size in universe_sizes]
        universe = [univ.loc[initial_rebalance_day] for univ in universes]
        unique_tickers = list(np.unique(universes[biggest_size_idx].values.flatten()))
        alpha_lookbacks = [curr.lookback for curr in alpha]

        # Load initial chunk
        self.chunk_start = su.trading_days_to_date(
            self.start_date, self.max_lookback + self.delay, lookback=True
        )
        self.chunk_end = self.chunk_end_date(self.chunk_start)
        all_data = self.get_data_chunk(
            list(set([factor for curr in alpha for factor in curr.factor_list])),
            unique_tickers,
            self.chunk_start,
            self.chunk_end
        )
        alpha_data = [
            AbstractBacktester.partition_universe(all_data, univ, curr.factor_list)
            for curr, univ in zip(alpha, universe)
        ]

        holdings_df = [pd.DataFrame(index=self.trading_days, columns=unique_tickers) for _ in alpha]
        returns = pd.DataFrame(index=self.trading_days, columns=names)
        # Run backtest
        for i, day in tqdm(enumerate(self.trading_days), disable=not progress_bar):
            print(day)
            # Load new chunk and append
            if day > self.chunk_end:
                # Append on new data chunk to all_data
                all_data = self.append_next_data_chunk(all_data, day, unique_tickers)

                # filter new updated all_data down to just include universe tickers.
                alpha_data = [
                    AbstractBacktester.partition_universe(all_data, univ, curr.factor_list)
                    for curr, univ in zip(alpha, universe)
                ]

            # Rebalance
            if len(remaining_rebalance_dates) > 0 and day >= remaining_rebalance_dates[0]:
                while len(remaining_rebalance_dates) > 0 and day >= remaining_rebalance_dates[0]:
                    remaining_rebalance_dates.pop(0)
                universe = [univ.loc[initial_rebalance_day] for univ in universes]
                alpha_data = [
                    AbstractBacktester.partition_universe(all_data, univ, curr.factor_list)
                    for curr, univ in zip(alpha, universe)
                ]

            # Filter down to daily data and compute holdings for the day
            day_index = all_data['ret'].index.get_loc(day)
            pool = (
                mp.Pool(processes=processes)
                if processes != 0
                else mp.Pool(processes=mp.cpu_count())
            )
            holdings = tqdm(
                pool.imap(
                    self._mp_backtest,
                    zip([day_index for _ in alpha], alpha, alpha_data, alpha_lookbacks)
                ),
                disable=not progress_bar
            )

            return_data = [all_data['ret'][univ].loc[day].values for univ in universe]
            ret = [np.nansum((ret * hold)) for ret, hold in zip(return_data, holdings)]
            for holding_df, holding in zip(holdings_df, holdings):
                holding_df.loc[day, universe] = holding
            returns.loc[day] = ret

        return returns, holdings_df
