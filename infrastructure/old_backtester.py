import datetime
import functools

import numpy as np
import pandas as pd
from siftools import sif_utils as su
from siftools.abstractalpha import AbstractAlpha

from configs import config


class Backtester:
    def __init__(self, start_date, end_date, universe_rebalance_dates,
                 universe_size, max_lookback, factors):
        # Initialize Backtester settings
        self.start_date = start_date
        self.end_date = end_date
        self.universe_rebalance_dates = universe_rebalance_dates
        self.universe_size = universe_size
        self.max_lookback = max_lookback
        self.factors = factors

        # Get the dates of the universe rebalances and get the universes on those dates
        print('Getting universes...')
        self.universes = self.get_universes(self.universe_size)

        # Load all data for backtest environment
        print('Loading data...')
        print('Getting trading days...')
        self.trading_days = su.get_trading_days(self.start_date, self.end_date)
        self.data = self.get_data()

    @functools.cached_property  # defines self.all_dates as the return value from below
    def all_dates(self):
        """
        Generates all the dates to rebalance the universe from yearly dates setting
        Returns:
            ndarray of datetime objects, sorted
        """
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
    def get_universes(self, n):
        """
        Loads the ticker universe for each universe rebalance date
        Returns:
            dictionary with rebalance dates as keys and universes as values
        """
        # Keeps cache of generated universes and returns from cache if already computed
        return su.get_universe_on_day(self.all_dates, n)

    def get_data(self):
        """
        Loads full dataset needed for the backtest
        Returns:
            dictionary of dataframes for each factor
        """
        print('Getting tickers...')
        # tickers = sorted(su.get_universe_tickers(self.universe_size, self.start_date, self.end_date))
        tickers = np.unique(self.universes.values.flatten()).tolist()  # set(daily_top_N) since rebalance can be any day
        tables = config.table_columns
        # Must pull data + max_lookback data points so full backtest can be conducted out of sample
        print('Getting buffered start date...')
        buffered_start_date = su.trading_days_to_date(self.start_date, self.max_lookback, lookback=True)

        # Loads all factors from each data table for required date range using settings defined in config.py
        print('Loading fundamental data...')
        fund_data = su.get_fundamental_data(tickers, buffered_start_date, self.end_date,
                                            list(set(self.factors).intersection(set(tables['fundamental']))))
        print('Loading equity data...')
        equity_data = su.get_equity_data(tickers, buffered_start_date, self.end_date,
                                         list(set(self.factors).intersection(set(tables['equity']))))
        print('Loading metadata...')
        metadata = su.get_metadata(tickers, list(set(self.factors).intersection(set(tables['metadata']))))
        metadata.index = metadata['ticker']  # make the ticker the index for the metadata
        metadata.drop('ticker', axis=1, inplace=True)

        # resample fundamental to all trading days (matches equity)
        print('Resampling fundamental data to daily...')
        fund_data = su.resample_index_dict(fund_data, su.get_trading_days(buffered_start_date, self.end_date))

        # Ensure all factors were successfully loaded
        if set(list(fund_data.keys()) + list(equity_data.keys()) + list(metadata.columns)) != set(self.factors):
            raise Exception("Not all factors were able to be loaded. Missing factors: {}".format(
                set(self.factors) - set(list(fund_data.keys()) + list(equity_data.keys()) + list(metadata.columns))))

        print('Creating data dictionary...')
        # Combine all dictionaries
        data = {}
        data.update(fund_data)
        data.update(equity_data)
        data.update(metadata)
        data['ret'] = data['close'].pct_change()  # compute returns to use later

        return data

    def partition_universe(self, tickers, factors, lookback=0):
        output = {}
        for factor in factors:
            if factor in config.table_columns['metadata']:
                # If metadata, just select the tickers from the factor and convert to numpy
                output[factor] = self.data[factor][tickers].values
            else:
                # Select the tickers from factor and then slice the unneeded lookback off
                # TODO: Triple check indexes
                output[factor] = self.data[factor][tickers].values[self.max_lookback - lookback - 1:]
        return output

    @staticmethod
    def partition_daily(data, day, lookback):
        output = {}
        for factor, data in data.items():
            if factor in config.table_columns['metadata']:
                # No additional slicing is needed for metadata as it is static data
                output[factor] = data
            else:
                # Selects the data from [today - lookback, today] inclusive (length = lookback + 1)
                output[factor] = data[day: day + lookback + 1]  # TODO: Triple check indexes
        return output

    def backtest_alpha(self, alpha, use_full_universe=True):
        """
        Computes holdings (and returns?) for alpha
        Args:
            alpha: sifpkg.AbstractAlpha object
            use_full_universe: if true, backtest will use universe size set in backtester object
        Returns:
            ndarray of holdings, returns
        """
        # Initialize alpha settings
        print('###  Running backtest  ###')
        lookback = alpha.lookback
        alpha_factors = alpha.factor_list
        n = self.universe_size if use_full_universe else alpha.universe_size

        # Check alpha has valid settings
        if (lookback > self.max_lookback or
                set(alpha_factors).intersection(self.factors) != set(alpha_factors) or
                n > self.universe_size):
            raise Exception("Alpha settings not compatible with backtest environment.")

        # Get the universes for this alpha and create count structure for updating the universe
        print('Getting universes for alpha...')
        universes = self.get_universes(n)
        unique_tickers = np.unique(universes.values.flatten())
        current_universe = universes.loc[self.all_dates[0]]  # self.all_dates[0] = self.start_date
        rebalance_dates = self.all_dates[1:]

        returns = pd.Series(index=self.trading_days)
        holdings_df = pd.DataFrame(index=self.trading_days, columns=unique_tickers)
        alpha_data = self.partition_universe(current_universe, alpha_factors, lookback)  # Starting data
        for i, day in enumerate(self.trading_days):
            print(f'i: {i}, day: {day}')
            # If it is a universe rebalance day, or it passed over a non-trading day, update the universe now
            if rebalance_dates.size > 0 and day >= rebalance_dates[0]:
                print('Rebalancing universe...')
                # Get the difference in rebalance dates to current day
                date_diff = rebalance_dates - day.to_pydatetime()
                past_dates = rebalance_dates[date_diff <= datetime.timedelta(0)]  # Only select present or past days
                # Universe is the most recently past date (idx == -1 because rebalance_dates is sorted)
                current_universe = universes.loc[past_dates[-1]]
                alpha_data = self.partition_universe(current_universe, alpha_factors, lookback)  # Update data
                rebalance_dates = rebalance_dates[date_diff > datetime.timedelta(0)]  # Shrink rebalance dates

            # Get data needed for today's computation
            daily_data = Backtester.partition_daily(alpha_data, i, lookback)
            # Pass lookback through for day to offset the partition which cuts off the day, this allows the same
            # intuitive indexing to be used in alpha creation, as demonstrated in example_alpha.py
            holdings = alpha.generate_day(lookback, daily_data)

            # compute returns using current_universe, store returns
            # TODO: CHECK INDEX!
            return_data = self.data['ret'][current_universe].loc[day].values
            ret = (return_data * holdings).sum()
            holdings_df.loc[day, current_universe] = holdings
            returns.loc[day] = ret

        return returns, holdings_df


if __name__ == "__main__":
    a = su.get_universe_on_day([datetime.datetime(2017, 1, 1), datetime.datetime(2018, 1, 1)], 2000)
    # settings = config.settings
    # obj = Backtester(settings['start_date'], settings['end_date'], settings['universe_rebalance_dates'],
    #                  settings['universe_size'], settings['max_lookback'], settings['factors'])
