import datetime
import functools
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

<<<<<<< HEAD:sif/infrastructure/backtesters/abstractbacktester.py
from sif.configs.config import DataStruct, Date
=======
from sif.configs.config import MBT_RESULT, SBT_RESULT, DataStruct, Date
>>>>>>> ryan/hyperopt:sif/sifinfra/backtesters/abstractbacktester.py
from sif.siftools import sif_utils as su
from sif.siftools.abstractalpha import AbstractAlpha


class AbstractBacktester(ABC):
    """Serves as foundation for backtester classes which implements common helper functions
    needed in backtesting alpha instances. Also holds trading days and basic environment settings
    with simple implementation of saving and loading locally and convention for implementing
    similar local storing of backtesters.

    Args:
        start_date: starting date of backtesting period
        end_date: ending date of backtesting period
        universe_rebalance_dates: List of month day tuples corresponding to annual calendar dates to
                                  recompute tickers within current trading universe
                                  Can also be string to use pandas resampling index
        max_lookback: the maximum lookback size of an alpha instance using this environment
        local_data: numpy data loaded from local disk, used to skip API calling. Should not be used
                    by user, but is accessed through the from_local method.
    """
    def __init__(
            self,
            start_date: Date,
            end_date: Date,
            universe_rebalance_dates: Union[List[Tuple[int, int]], str],
            max_lookback: int,
            delay: int = 1,
            local_data: Optional[str] = None,
    ):
        if start_date >= end_date or max_lookback < 0 or delay < 0:
            raise AttributeError("Initial settings are invalid")
        if delay == 0:
            logging.warning(
                "Using a delay of 0 allows the backtester to use the current day's data on each day. "
                "This could lead to lookahead bias as most data is not available at the beginning of the day."
            )

        # Initialize Backtester settings
        logging.info('Initializing abstract settings')
        self.start_date = start_date
        self.end_date = end_date
        self.universe_rebalance_dates = universe_rebalance_dates
        self.max_lookback = max_lookback
        self.delay = delay

        if local_data is not None:
            logging.info('Processing local data in abstract')
            if not isinstance(local_data, (Tuple, List)):
                raise EnvironmentError("Error loading local data. Local data must be a tuple or "
                                       "list. Check documentation for additional details")
            self.trading_days, *self.loaded_data = local_data
        else:
            logging.info('Getting trading days from api')
            self.trading_days = su.get_trading_days(self.start_date, self.end_date)

    @property
    def settings(self) -> Dict[str, Any]:
        """Creates a dictionary with the current backtester's environment settings. Matches keyword
        argument naming schema

        Returns:
            Dictionary of settings and their values
        """
        settings = {
            'start_date': self.start_date,
            'end_date': self.end_date,
            'universe_rebalance_dates': self.universe_rebalance_dates,
            'max_lookback': self.max_lookback,
            'delay': self.delay
        }
        return settings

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
        elif isinstance(self.universe_rebalance_dates, str):
            all_dates = pd.Series(
                index=[self.start_date, self.end_date]
            ).resample(self.universe_rebalance_dates).ffill().index.to_pydatetime()
            start_arr = np.array([self.start_date])
            all_dates = np.concatenate([start_arr, all_dates])
        elif isinstance(self.universe_rebalance_dates, list):
            dates = self.universe_rebalance_dates
            all_dates = [self.start_date]  # must rebalance on start day for initial universe

            # Add each date for each year of the backtest
            for year in range(self.start_date.year, self.end_date.year + 1):
                for month, day in dates:
                    all_dates.append(datetime.datetime(day=day, month=month, year=year))
        elif isinstance(self.universe_rebalance_dates, np.ndarray):
            # TODO: Add strict checking here
            all_dates = self.universe_rebalance_dates
        else:
            raise AttributeError(f"Universe rebalance dates must be either a list of (MONTH, DAY)"
                                 f" tuples, or a string for pandas date resampling."
                                 f" Got type: {type(self.universe_rebalance_dates)} instead.")

        # Convert to numpy and remove dates out of end date bound
        np_dates = np.array(all_dates)
        cleaned_dates = np.sort(np.unique(np_dates[np_dates <= self.end_date]))
        return cleaned_dates

    def get_universes(self, n: int, meta_dict: Optional[Dict[str, Union[List[Any], Any]]] = None) -> pd.DataFrame:
        """Loads the ticker universe for each universe rebalance date

        Args:
            n: number of tickers to include in universe
            meta_dict: Optional parameter to specify metadata fields to filter tickers on.
                       See sif.siftools.sif_utils.get_universe_on_day for more details

        Returns:
            dictionary with rebalance dates as keys and universes as values
        """
        # Keeps cache of generated universes and returns from cache if already computed
        return su.get_universe_on_day(self.all_rebalance_dates, n, meta_dict=meta_dict)

    @staticmethod
    def partition_universe(data: DataStruct, tickers: List[str], factors: List[str]) -> DataStruct:
        """Filter down data to only include given tickers

        Args:
            data: dictionary of factor dataframes
            tickers: tickers in the universe
            factors: factors to include

        Returns:
            dictionary of factor numpy arrays
        """
        output = {}
        for factor in set(factors).union({'ret'}):
            df = data[factor]
            try:
                dtype = su.guess_factor_type(df, factor)
            except ValueError as err:
                raise ValueError(f"Error encountered getting type for factor: {factor}") from err
            if dtype == 'series':
                output[factor] = df
            elif dtype == 'ticker':
                output[factor] = df[tickers]
            elif dtype == 'frame':
                ticker_diff = set(tickers) - set(df.columns)
                df[list(ticker_diff)] = np.nan
                data[factor].sort_index(axis=1, inplace=True)
                output[factor] = df[tickers]
        return output

    @staticmethod
    def partition_daily(data: DataStruct, day: int, lookback: int, delay: int) -> DataStruct:
        """Takes a dictionary of numpy array with factor data and filters down to just
                 a single days values

        Args:
            data: dictionary of numpy array containing data for each factor
            day: index corresponding to the current day
            lookback: number of days to include in the filtered daily partition

        Returns:
            dictionary of numpy array of factor data for the day
        """
        output = {}
        for factor, df in data.items():
            try:
                dtype = su.guess_factor_type(df, factor)
            except ValueError as err:
                raise ValueError(f"Error encountered getting type for factor: {factor}\n{err}")
            if dtype == 'series':
                output[factor] = df.values[day - lookback - delay: day - delay + 1]
            elif dtype == 'ticker':
                output[factor] = df.values
            elif dtype == 'frame':
                output[factor] = df.values[day - lookback - delay: day - delay + 1]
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
        np.save(file_path, (self.settings, self.trading_days))
        logging.info(f"Backtester succesfully saved to: {file_path}")
        return 0

    @abstractmethod
    def backtest(
            self, alpha: Union[AbstractAlpha, List[AbstractAlpha]]
    ) -> Union[SBT_RESULT, MBT_RESULT]:
        raise NotImplementedError('Class inheriting from Backtester must implement backtest method')
