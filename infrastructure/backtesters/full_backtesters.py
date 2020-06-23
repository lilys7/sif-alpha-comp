import datetime
import os
from typing import List, Optional, Tuple, Union

import numpy as np
import pandas as pd

from configs import config
from configs.config import DataStruct, Date
from infrastructure.backtesters.abstractbacktester import AbstractBacktester
from siftools import sif_utils as su
from siftools.abstractalpha import AbstractAlpha


class FullBacktester(AbstractBacktester):
    def __init__(
            self,
            start_date: Date,
            end_date: Date,
            universe_rebalance_dates: List[Tuple[int, int]],
            universe_size: int,
            max_lookback: int,
            factors: List[str],
            load_from_dir: Optional[str] = None,
    ):
        # Initialize Backtester settings
        self.start_date = start_date
        self.end_date = end_date
        self.universe_rebalance_dates = universe_rebalance_dates
        self.universe_size = universe_size
        self.max_lookback = max_lookback
        self.factors = factors

        if load_from_dir is not None:
            self.data = np.load(os.path.join(load_from_dir, 'data.npy'), allow_pickle=True).item()
            self.universes = np.load(
                os.path.join(load_from_dir, 'universes.npy'), allow_pickle=True
            ).item()
        else:
            self.universes = self.get_universes(self.universe_size)
            self.data = self.get_data()

    def save_local(self, directory: str):
        assert os.path.isdir(directory)

        np.save(os.path.join(directory, 'data.npy'), self.data)
        np.save(os.path.join(directory, 'universes.npy'), self.universes)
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
        print('Getting buffered start date...')
        buffered_start_date = su.trading_days_to_date(
            self.start_date, self.max_lookback, lookback=True
        )

        # Loads all factors from each data table for required date range
        # using settings defined in config.py
        print('Loading fundamental data...')
        fund_data = su.get_fundamental_filled(
            tickers,
            buffered_start_date,
            self.end_date,
            list(set(self.factors).intersection(set(tables['fundamental']))),
            dates=self.trading_days,
        )
        print('Loading equity data...')
        equity_data = su.get_equity_data(
            tickers,
            buffered_start_date,
            self.end_date,
            list(set(self.factors).intersection(set(tables['equity']))),
        )
        print('Loading metadata...')
        metadata = su.get_metadata(
            tickers, list(set(self.factors).intersection(set(tables['metadata'])))
        )
        metadata.index = metadata['ticker']  # make the ticker the index for the metadata
        metadata.drop('ticker', axis=1, inplace=True)

        # Ensure all factors were successfully loaded
        if set(list(fund_data.keys()) + list(equity_data.keys()) + list(metadata.columns)) != set(
                self.factors
        ):
            raise Exception(
                "Not all factors were able to be loaded. Missing factors: {}".format(
                    set(self.factors)
                    - set(
                        list(fund_data.keys()) + list(equity_data.keys()) + list(metadata.columns)
                    )
                )
            )

        print('Creating data dictionary...')
        # Combine all dictionaries
        data = {}
        data.update(fund_data)
        data.update(equity_data)
        data.update(metadata)
        data['ret'] = data['close'].pct_change()  # compute returns to use later

        return data


class FullSingleBacktester(FullBacktester):
    def backtest(
            self, alpha: AbstractAlpha, use_env_universe: bool = False
    ) -> Tuple[pd.Series, pd.DataFrame]:
        # Initialize alpha settings
        print('###  Running backtest  ###')
        lookback = alpha.lookback
        alpha_factors = alpha.factor_list

        # Check alpha has valid settings
        if lookback > self.max_lookback or set(alpha_factors).intersection(self.factors) != set(
                alpha_factors
        ):
            raise Exception("Alpha settings not compatible with backtest environment.")

        # Get the universes for this alpha and create count structure for updating the universe
        print('Getting universes for alpha...')
        if use_env_universe or self.universe_size == alpha.universe_size:
            universes = self.universes
        else:
            universes = self.get_universes(alpha.universe_size)
        unique_tickers = np.unique(universes.values.flatten())
        current_universe = universes.loc[self.start_date]
        rebalance_dates = self.all_rebalance_dates[1:]

        returns = pd.Series(index=self.trading_days)
        holdings_df = pd.DataFrame(index=self.trading_days, columns=unique_tickers)
        alpha_data = self.partition_universe(
            current_universe, alpha_factors, lookback
        )  # Starting data
        for i, day in enumerate(self.trading_days):
            # Rebalance
            if rebalance_dates.size > 0 and day >= rebalance_dates[0]:
                # Get the difference in rebalance dates to current day
                date_diff = rebalance_dates - day.to_pydatetime()
                past_dates = rebalance_dates[
                    date_diff <= datetime.timedelta(0)
                ]  # Only select present or past days
                # Universe is the most recently past,
                # which is(idx == -1 because rebalance_dates is sorted)
                current_universe = universes.loc[past_dates[-1]]
                alpha_data = self.partition_universe(
                    current_universe, alpha_factors, lookback
                )  # Update data
                rebalance_dates = rebalance_dates[
                    date_diff > datetime.timedelta(0)
                ]  # Shrink rebalance dates

            # Get data needed for today's computation
            daily_data = AbstractBacktester.partition_daily(alpha_data, i, lookback)
            holdings = alpha.generate_day(lookback, daily_data)

            # compute returns using current_universe, store returns
            # TODO: CHECK INDEX!
            return_data = self.data['ret'][current_universe].loc[day].values
            ret = (return_data * holdings).sum()
            holdings_df.loc[day, current_universe] = holdings
            returns.loc[day] = ret

        return returns, holdings_df


class FullMultipleBacktester(FullBacktester):
    def backtest(
            self, alpha: List[AbstractAlpha], use_env_universe: bool = False
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        raise NotImplementedError('Full Multiple Backtest has not yet been implemented.')
