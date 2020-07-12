import datetime
import unittest
import pandas as pd
import numpy as np

from infrastructure.backtesters import abstractbacktester
from configs import config
from siftools import sif_utils as su

class TestAbstractBacktester(unittest.TestCase):
    def setUp(self) -> None:
        pass

    def test_partition_daily_forward_bias(self):
        """Test that partition_daily cuts off any future data eliminating any chance of future bias.
        This tests that a single factor after parition_daily does not contain any future information"""
        start_date = datetime.datetime(year=2019, month=1, day=2)
        end_date = datetime.datetime(year=2020, month=1, day=2)

        dates = su.get_trading_days(start_date, end_date)

        # Creating close price data so that no two days have the same price
        close_value = 10
        close_df = pd.DataFrame(index=dates, columns=['test_ticker'])
        for i in range(len(dates)):
            close_df['test_ticker'].iloc[i] = close_value
            close_value += 1

        data_dict = {'close': close_df.values}
        day = 10
        lookback = 10

        # for each day do the partitioning and validate
        for i in range(day, len(dates)):
            daily_data = abstractbacktester.AbstractBacktester.partition_daily(data_dict, day, lookback=lookback)

            # Assert none of the prices in the daily_data are the same as today's price
            for close_price in daily_data['close'][:, 0]:
                self.assertNotEqual(close_price, close_df['test_ticker'].values[i])

    def test_partition_universe(self):
        """Tests that partiion_universe in abstractbacktester filters tickers and returns expected data"""

        # Creating test data
        start_date = datetime.datetime(year=2018, month=1, day=2)
        end_date = datetime.datetime(year=2020, month=1, day=2)
        dates = su.get_trading_days(start_date, end_date)
        tickers = ['test_0', 'test_1', 'test_2', 'test_3']

        close_df = pd.DataFrame(index=dates, columns=tickers)
        for i, ticker in enumerate(tickers):
            close_price = 20 * i
            for date in list(dates):
                close_df.loc[date][ticker] = close_price
                close_price += 1

        data_dict = {'close': close_df}
        data_dict['ret'] = data_dict['close'].pct_change()

        universe = ['test_1', 'test_3']
        partitioned_dict = abstractbacktester.AbstractBacktester.partition_universe(data_dict, universe, ['close'])

        # Validating results
        for factor, data_arr in partitioned_dict.items():
            expected = data_dict[factor][universe].values.astype('float64')
            actual = data_arr.astype('float64')

            # Validate shape of data is as expected
            self.assertTrue((expected.shape == actual.shape))

            # Validate that values in dictionary are same as those in original data
            self.assertTrue(np.isclose(expected, actual, equal_nan=True).all())


if __name__ == "__main__":
    unittest.main()
