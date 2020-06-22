import datetime
import unittest
import pandas as pd

from backtesters import chunked_backtesters as cb, abstractbacktester
from configs import config
from siftools import sif_utils as su
import example_alpha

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
