import datetime
import unittest
import pandas as pd

from backtesters import chunked_backtesters as cb, abstractbacktester
from configs import config
from siftools import sif_utils as su
import example_alpha

"""
Unit tests for alpha pool infrastructure
"""


class TestChunkedSingleBacktester(unittest.TestCase):
    def setUp(self):
        # Create backtester object
        self.backtester = cb.ChunkedSingleBacktester(datetime.datetime(day=1, month=1, year=2016),
                                                     datetime.datetime(day=31, month=12, year=2017),
                                                     [(1, 1), (4, 1), (7, 1), (10, 1)], 100, 250)

    def test_get_data_chunk_non_metadata(self):
        """Verifying that get_data_chunk gets all specified factors from beginning date to end date.
        Note this is only for non-metadata factors"""
        factor_list = config.table_columns['fundamental'][6:] + config.table_columns['equity'][2:-1]
        tickers = ['AAPL', 'GOOGL', 'JNJ', 'BIP']
        chunk_start = su.trading_days_to_date(self.backtester.start_date, 1)
        chunk_end = self.backtester.chunk_end_date(chunk_start)

        data = self.backtester.get_data_chunk(factor_list, tickers, chunk_start, chunk_end)
        number_of_trading_days = len(data[factor_list[0]].index)
        for factor in factor_list:
            # Check all factors are contained in data dictionary
            if factor not in data.keys():
                self.fail(f"Queried data does not have {factor}")

            # Checking that start and end dates are all the same
            self.assertEqual(data[factor].index[0], chunk_start)
            self.assertEqual(data[factor].index[-1], chunk_end)

            # Check length is same for all
            self.assertEqual(len(data[factor].index), number_of_trading_days)

    def test_backtest_alpha_basic(self):
        """Basic unit test of backtest_alpha(). This test is here just to test that the data flows
        through the entire process correctly"""
        alpha = example_alpha.Alpha()
        returns, holdings_df = self.backtester.backtest(alpha)

        # No NaNs should be present in returns series
        self.assertFalse(returns.isnull().values.any())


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


if __name__ == "__main__":
    unittest.main()
