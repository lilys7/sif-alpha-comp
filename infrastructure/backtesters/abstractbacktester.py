import datetime
import functools
import itertools
import logging
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from tqdm import tqdm

from configs import config
from configs.config import DataStruct, Date
from siftools import sif_utils as su
from siftools.abstractalpha import AbstractAlpha


class AbstractBacktester:
    def __init__(
            self,
            start_date: Date,
            end_date: Date,
            universe_rebalance_dates: List[Tuple[int, int]],
            max_lookback: int,
            local_data: Optional[str] = None,
    ):
        if start_date >= end_date or max_lookback < 0:
            raise AttributeError("Initial settings are invalid")

        # Initialize Backtester settings
        logging.info('Initializing abstract settings')
        self.start_date = start_date
        self.end_date = end_date
        self.universe_rebalance_dates = universe_rebalance_dates
        self.max_lookback = max_lookback

        if local_data is not None:
            logging.info('Processing local data in abstract')
            if not isinstance(local_data, (Tuple, List)):
                raise EnvironmentError("Error loading local data. Local data must be a tuple or "
                                       "list. Check documentation for additional details")
            self.trading_days, *self.loaded_data = local_data
        else:
            logging.info('Getting trading days from api')
            self.trading_days = su.get_trading_days(self.start_date, self.end_date)

    @functools.cached_property  # defines self.all_dates as the return value from below
    def all_rebalance_dates(self):
        """
        Generates all the dates to rebalance the universe from yearly dates setting
        Returns:
            ndarray of datetime objects, sorted
        """
        # No rebalance dates given never rebalance
        if not self.universe_rebalance_dates:
            return np.array([self.start_date])

        dates = self.universe_rebalance_dates
        all_dates = [self.start_date]  # must rebalance on start day for initial universe

        # Add each date for each year of the backtest
        for year in range(self.start_date.year, self.end_date.year + 1):
            for month, day in dates:
                all_dates.append(datetime.datetime(day=day, month=month, year=year))

        # Convert to numpy and remove dates out of end date bound
        np_dates = np.array(all_dates)
        cleaned_dates = np.sort(np.unique(np_dates[np_dates <= self.end_date]))
        return cleaned_dates

    @functools.lru_cache(maxsize=None)
    def get_universes(self, n: int) -> pd.DataFrame:
        """Loads the ticker universe for each universe rebalance date

        :param n: number of tickers to include in universe
        :return: dictionary with rebalance dates as keys and universes as values
        """
        # Keeps cache of generated universes and returns from cache if already computed
        return su.get_universe_on_day(self.all_rebalance_dates, n)

    @staticmethod
    def partition_universe(data: DataStruct, tickers: List[str], factors: List[str]) -> DataStruct:
        """Filter down data to only include given tickers

        :param data: dictionary of factor dataframes
        :param tickers: tickers in the universe
        :param factors: factors to include
        :return: dictionary of factor numpy arrays
        """
        output = {}
        for factor in factors + ['ret']:
            if factor in config.table_columns['metadata']:
                # If metadata, just select the tickers from the factor and convert to numpy
                output[factor] = data[factor][tickers].values
            else:
                # Select the tickers from factor and then slice the unneeded lookback off
                # TODO: Triple check indexes
                ticker_diff = set(tickers) - set(data[factor].columns)
                for missing_ticker in ticker_diff:
                    data[factor][missing_ticker] = np.nan
                data[factor].sort_index(axis=1, inplace=True)
                output[factor] = data[factor][tickers].values
        return output

    @staticmethod
    def partition_daily(data: DataStruct, day: int, lookback: int) -> DataStruct:
        """Takes a dictionary of numpy array with factor data and filters down to just
         a single days values

        :param data: dictionary of numpy array containing data for each factor
        :param day: index corresponding to the current day
        :param lookback: number of days to include in the filtered daily partition
        :return: dictionary of numpy array of factor data for the day
        """
        output = {}
        for factor, df in data.items():
            if factor in config.table_columns['metadata']:
                # No additional slicing is needed for metadata as it is static data
                output[factor] = df
            else:
                # Selects the data from [today - lookback, today] inclusive (length = lookback + 1)
                output[factor] = df[day - lookback : day]  # TODO: Triple check indexes
        return output

    @classmethod
    def from_local(cls, file: str) -> 'AbstractBacktester':
        """Loads backtester object using locally saved data

        Assumes that the data being loaded is a tuple where the first two elements are backtester
        settings and trading days respectively.

        Args:
            file: path to data file to load from

        Returns:
            backtester object with preloaded data
        """
        logging.info('Loading data from local')
        settings, *data = tuple(np.load(file, allow_pickle=True))
        logging.info('Creating backtester object from local data')
        backtester = cls(**settings, local_data=data)
        return backtester

    def get_settings(self) -> Dict[str, Any]:
        """Creates a dictionary with the current backtester's environment settings. Matches keyword
        argument naming schema

        Returns:
            Dictionary of settings and their values
        """
        settings = {'start_date': self.start_date,
                    'end_date': self.end_date,
                    'universe_rebalance_dates': self.universe_rebalance_dates,
                    'max_lookback': self.max_lookback}
        return settings

    def save_local(self, file_path: str) -> int:
        """Saves backtester settings and data locally using numpy's save

        Any child class that overrides this method must save a tuple where the first two elements
        are the backtester's settings and trading days respectively. Any additional elements after
        the second will be saved as a tuple in self.loaded_data if/when the backtester is reloaded

        Args:
            file_path: path to output data to
        Returns:
            0 on success, throws error otherwise
        """
        logging.info(f"Saving backtester to local: {file_path}")
        np.save(file_path, (self.get_settings(), self.trading_days))
        logging.info(f"Backtester succesfully saved to: {file_path}")
        return 0

    def backtest(
            self, alpha: Union[AbstractAlpha, List[AbstractAlpha]]
    ) -> Union[Tuple[pd.Series, pd.DataFrame], Tuple[pd.DataFrame, List[pd.DataFrame]]]:
        raise NotImplementedError('Class inheriting from Backtester must implement backtest method')

    def gridsearch(
            self, alpha_mod,
            param_grid: Dict[str, List[Any]],
            score: Union[str, Callable] = 'return'
    ) -> Dict[str, Any]:
        """Performs exhaustive search over given parameters to find the best Alpha as evaluated
        by the score parameter

        Args:
            alpha_mod: Uninitialized alpha class
            param_grid: dictionary of parameters and lists of options
            score: scoring function for evaluation. Can specify string or pass custom callable func.
                   Currently supports:
                       'return': highest cumulative return

        Returns:
            Dictionary of parameters with single values corresponding to best parameters
        """
        params = param_grid.keys()
        options = param_grid.values()
        grid_iter = itertools.product(*options)

        logging.info('Creating alphas')
        grids = [dict(zip(params, i)) for i in grid_iter]
        alphas = [alpha_mod(**grid) for grid in grids]

        logging.info('Getting returns and holdings for alphas')
        returns, holdings = self.backtest(alphas)

        if isinstance(score, str):
            if score.casefold() == 'return':
                best = np.argmax(returns.sum().values)
                return grids[int(best)]
            else:
                raise NotImplementedError("score paramater currently only supports 'return'")
        elif callable(score):
            best = score(returns, holdings)
            return grids[best]
        else:
            raise AttributeError(f"score parameter must be string or callable, got {type(score)}. "
                                 f"Check documentation for additional details")
