"""Includes different class variations of Full backtest type which loads all data into memory
before performing backtest"""
import logging
import multiprocessing as mp
from functools import partial
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from tqdm import tqdm

from sif_project.configs import config
from sif_project.configs.config import DataStruct, Date
from sif_project.infrastructure.backtesters.abstractbacktester import AbstractBacktester
from sif_project.siftools import sif_utils as su
from sif_project.siftools.abstractalpha import AbstractAlpha

logging.basicConfig(
    format='%(asctime)s.%(msecs)03d (%(levelname)s): %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
)


class FullBacktester(AbstractBacktester):
    """Child of AbstractBacktester which implements functionality for loading all data initially,
    and then performing the backtest process with all data stored in memory.

    TL;DR Memory expensive, Quick backtest

    Args:
        start_date: starting date of backtesting period
        end_date: ending date of backtesting period
        universe_rebalance_dates: List of month day tuples corresponding to annual calendar dates to
                                  recompute tickers within current trading universe
        max_lookback: the maximum lookback size of an alpha instance using this environment
        universe_size: number of tickers to be in trading universe at each given rebalance date
        factors: list of factors needed for alpha holdings computation. Alpha instance must use
                 a subset of this list of factors in its generate_day method
        local_data: numpy data loaded from local disk, used to skip API calling. Should not be used
                    by user, but is accessed through the from_local method.
    """
    def __init__(
            self,
            start_date: Date,
            end_date: Date,
            universe_rebalance_dates: Union[List[Tuple[int, int]], str],
            max_lookback: int,
            universe_size: int,
            factors: List[str],
            local_data: Optional[str] = None,
    ):
        # Check invalid parameters specific to FullBacktester
        if universe_size < 1:
            raise AttributeError("Universe size must be >= 1")
        if not factors or not all(factor in config.all_factors for factor in factors):
            raise AttributeError("Factors is empty or contains factor not available in database")

        super(FullBacktester, self).__init__(
            start_date, end_date, universe_rebalance_dates, max_lookback, local_data=local_data
        )
        logging.info('Initializing full backtester settings')
        self.universe_size = universe_size
        self.factors = factors

        if local_data is not None:
            logging.info('Loading data and universes from local data')
            self.data, self.universes = self.loaded_data
        else:
            logging.info('Getting universes from api')
            self.universes = self.get_universes(self.universe_size)
            logging.info('Getting data')
            self.data = self.get_data()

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
                    'universe_size': self.universe_size,
                    'factors': self.factors}
        return settings

    def save_local(self, file_path: str):
        """Overrides super method, adding data and universes to the saved output

        Args:
            file_path: path to output data to
        Returns:
            0 on success, throws error otherwise
        """
        np.save(file_path, (self.settings, self.trading_days, self.data, self.universes))
        return 0

    def backtest(
            self, alpha: Union[AbstractAlpha, List[AbstractAlpha]], use_env_universe: bool = False
    ) -> Tuple[Union[pd.Series, pd.DataFrame], pd.DataFrame]:
        raise NotImplementedError(
            'Class inheriting from FullBacktester must implement backtest method'
        )

    def get_data(self) -> DataStruct:
        """
        Loads full dataset needed for the backtest
        Returns:
            dictionary of dataframes for each factor
        """
        tickers = np.unique(self.universes.values.flatten()).tolist()
        tables = config.table_columns
        # Must pull data + max_lookback data points so full backtest can be conducted out of sample
        logging.info('Finding buffered start from api')
        buffered_start_date = su.trading_days_to_date(
            self.start_date, self.max_lookback, lookback=True
        )
        buffered_trading_days = su.get_trading_days(buffered_start_date, self.start_date)
        buffered_trading_days = pd.Series(buffered_trading_days.append(self.trading_days).unique())

        # Loads all factors from each data table for required date range
        # using settings defined in config.py
        logging.info('Loading fundamental filled data')
        fund_data = su.get_fundamental_filled(
            tickers,
            buffered_start_date,
            self.end_date,
            list(set(self.factors).intersection(set(tables['fundamental']))),
            dates=buffered_trading_days,
        )
        logging.info('Loading daily equity data')
        equity_data = su.get_equity_data(
            tickers,
            buffered_start_date,
            self.end_date,
            list(set(self.factors).intersection(set(tables['equity']))),
        )
        logging.info('Loading metadata')
        metadata = su.get_metadata(
            tickers, list(set(self.factors).intersection(set(tables['metadata'])))
        )
        metadata.index = metadata['ticker']  # make the ticker the index for the metadata
        metadata.drop('ticker', axis=1, inplace=True)

        logging.info('Creating data structure')
        # Combine all dictionaries
        data = {}
        data.update(fund_data)
        data.update(equity_data)
        data.update(metadata)

        # Ensure all factors were successfully loaded
        if not set(self.factors).issubset(set(data.keys())):
            raise Exception(
                "Not all factors were able to be loaded. Missing factors: {}".format(
                    set(self.factors) - set(data.keys())
                )
            )

        logging.info('Calculating return dataframe')
        data['ret'] = data['close'].pct_change()  # compute returns to use later

        return data


class FullSingleBacktester(FullBacktester):
    """Child of FullBacktester which handles backtesting a single alpha per backtest call"""
    def backtest(
            self, alpha: AbstractAlpha, use_env_universe: bool = True, progress_bar: bool = True
    ) -> Tuple[pd.Series, pd.DataFrame]:
        """Performs backtest process over given environment settings, using the given alpha
        instance's generate_day() function to compute holdings everyday

        Args:
            alpha: alpha instance for holdings computation
            use_env_universe: Default True, will use environment's universe size.
                              If False, environment will load new universe based on alpha
                              universe size <warning - requires API call>
            progress_bar: Default True, if False, progress bar (tqdm) will not be output for day
                          range of backtest

        Returns:
            returns and holdings for the given alpha instance over the environment's time range
        """
        # Initialize alpha settings
        lookback = alpha.lookback
        alpha_factors = alpha.factor_list

        # Check alpha has valid settings
        if lookback > self.max_lookback or set(alpha_factors) - set(self.factors):
            raise Exception("Alpha settings not compatible with backtest environment.")

        # Get the universes for this alpha and create count structure for updating the universe
        if use_env_universe or self.universe_size == alpha.universe_size:
            logging.info('Using environment universe')
            universes = self.universes
        else:
            logging.info('Getting alpha universes from api')
            logging.warning(f"Loading alpha universe slows down overall backtest. Consider "
                            f"setting backtest environment to use the same universe.\nBacktest"
                            f" Universe Size: {self.universe_size}\nAlpha Universe Size: "
                            f"{alpha.universe_size}")
            universes = self.get_universes(alpha.universe_size)
        # Get current tickers, universe, and rebalance dates
        unique_tickers = np.unique(universes.values.flatten())
        current_universe = universes.loc[self.start_date]
        rebalance_dates = list(self.all_rebalance_dates[1:]).copy()

        # Create data structures for storing output
        returns = pd.Series(index=self.trading_days)
        holdings_df = pd.DataFrame(index=self.trading_days, columns=unique_tickers)
        alpha_data = self.partition_universe(
            self.data, current_universe, alpha_factors
        )  # Starting data
        logging.info("Backtesting")
        for i, day in tqdm(enumerate(self.trading_days), disable=not progress_bar):
            logging.info(f"{i}: {day}")
            # Rebalance
            if len(rebalance_dates) > 0 and day >= rebalance_dates[0]:
                logging.info('Rebalancing universe')
                while len(rebalance_dates) > 0 and day >= rebalance_dates[0]:
                    rebalance_day = rebalance_dates.pop(0)

                current_universe = universes.loc[rebalance_day]
                alpha_data = AbstractBacktester.partition_universe(
                    self.data, current_universe, alpha_factors
                )

            # Get data needed for today's computation
            day_index = self.data['ret'].index.get_loc(day)
            daily_data = self.partition_daily(alpha_data, day_index, lookback)
            logging.info('Calculating holdings')
            holdings = alpha.generate_day(lookback - 1, daily_data)
            logging.info('Holdings calculated')

            # compute returns using current_universe, store returns
            # TODO: CHECK INDEX!
            return_data = self.data['ret'][current_universe].loc[day].values
            ret = (return_data * holdings).sum()
            holdings_df.loc[day, current_universe] = holdings
            returns.loc[day] = ret

        return returns, holdings_df


class FullMultipleBacktester(FullSingleBacktester):
    """Child of FullSingleBacktester which uses parent backtest function repeatedly to compute
    backtest results for a list of alphas at once. Also uses multiprocessing to significantly
    improve the runtime of backtesting multiple alphas."""
    def single_backtest(
            self, alpha: List[AbstractAlpha],
            use_env_universe: bool = True,
            progress_bar: bool = True,
            names: Optional[List[str]] = None,
    ) -> Tuple[pd.DataFrame, List[pd.DataFrame]]:
        """Performs backtest process over given environment settings, using list of alpha
        instance's given without using any multiprocessing.

        Args:
            alpha: list of alpha instances for holdings computation
            use_env_universe: Default True, will use environment's universe size.
                              If False, environment will load new universe based on alpha
                              universe size <warning - requires API call>
            progress_bar: Default True, if False, progress bar (tqdm) will not be output for
                          completion of alpha computations
            names: names to label returns for alpha instances

        Returns:
            returns and holdings for the given alpha instances over the environment's time range
        """
        logging.info('Getting names for alpha objects')
        # Create data structure for output
        returns = pd.DataFrame(index=self.trading_days, columns=names)
        holdings = []
        # Iterate through alphas and compute results sequentially using single backtest function
        for name, a in tqdm(zip(names, alpha), disable=not progress_bar):
            logging.info(f"Backtesting alpha: {name}")
            ret, hold = super().backtest(a, use_env_universe=use_env_universe, progress_bar=False)
            returns[name] = ret
            holdings.append(hold)

        return returns, holdings

    def _mp_backtest(self, a, use_env_universe: bool = True):
        """Private function needed because of multiprocessing not supporting lambda functions
        Args:
            a: alpha instance
            use_env_universe: use_env_universe parameter used in passthrough to parent backtest

        Returns:
            Results of single alpha backtest
        """
        return super().backtest(a, use_env_universe=use_env_universe, progress_bar=False)

    def multi_backtest(
            self, alpha: List[AbstractAlpha],
            use_env_universe: bool = True,
            progress_bar: bool = True,
            names: Optional[List[str]] = None,
            processes: int = 0
    ) -> Tuple[pd.DataFrame, List[pd.DataFrame]]:
        """Uses multiprocessing to backtest a list of alpha instance's given the environment's
        settings and the number of processes given

        Args:
            alpha: list of alpha instances for holdings computation
            use_env_universe: Default True, will use environment's universe size.
                              If False, environment will load new universe based on alpha
                              universe size <warning - requires API call>
            progress_bar: Default True, if False, progress bar (tqdm) will not be output for
                          completion of alpha computations
            names: names to label returns for alpha instances
            processes: number of CPUs to use for multiprocessing
                       Default 0, uses as many as available

        Returns:
            returns and holdings for the given alpha instances over the environment's time range
        """
        returns = pd.DataFrame(index=self.trading_days, columns=names)
        holdings = []

        # Create partial function that only needs alpha parameter
        bt_func = partial(self._mp_backtest, use_env_universe=use_env_universe)

        logging.info("Running pooled multiprocessing backtest")
        pool = mp.Pool(processes=processes) if processes != 0 else mp.Pool(processes=mp.cpu_count())
        results = tqdm(pool.imap(bt_func, alpha), disable=not progress_bar)

        # Process results into output format
        logging.info("Processing results into output format")
        for name, (ret, hold) in zip(names, results):
            returns[name] = ret
            holdings.append(hold)

        return returns, holdings

    def backtest(
            self, alpha: List[AbstractAlpha],
            use_env_universe: bool = True,
            progress_bar: bool = True,
            names: Optional[List[str]] = None,
            processes: Optional[int] = 0
    ) -> Tuple[pd.DataFrame, List[pd.DataFrame]]:
        """Overrides the single backtest method to give optional functionality to use
        multiprocessing in backtesting a list of alpha instances using the environment's settings

        Args:
            alpha: list of alpha instances for holdings computation
            use_env_universe: Default True, will use environment's universe size.
                              If False, environment will load new universe based on alpha
                              universe size <warning - requires API call>
            progress_bar: Default True, if False, progress bar (tqdm) will not be output for
                          completion of alpha computations
            names: names to label returns for alpha instances
            processes: number of CPUs to use for multiprocessing, if None, does not use
                       multiprocessing. Default 0, uses all availble CPUs

        Returns:
            returns and holdings for the given alpha instances over the environment's time range
        """
        logging.info('Getting names for alphas')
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
        if processes is not None:
            if processes < 0:
                raise AttributeError("Number of processes must be a positive number or 0 to use"
                                     "all available cores!")
            logging.info(f"Running multiprocessing backtest using "
                         f"{processes if processes else mp.cpu_count()} CPUs")
            return self.multi_backtest(alpha, use_env_universe, progress_bar, names, processes)

        logging.info('Running backtest with single CPU')
        return self.single_backtest(alpha, use_env_universe, progress_bar, names)
