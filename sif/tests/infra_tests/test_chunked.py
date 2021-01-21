import datetime
import unittest

<<<<<<< HEAD
from sif.infrastructure import example_alpha
from sif.infrastructure.backtesters import chunked_backtesters as cb

"""
Unit tests for alpha pool infrastructure
=======
from sif.sifinfra import example_alpha
from sif.sifinfra.backtesters import chunked_backtesters as cb

"""
Unit tests for alpha pool sifinfra
>>>>>>> ryan/hyperopt
"""


class TestChunkedSingleBacktester(unittest.TestCase):
    def setUp(self):
        # Create backtester object
        self.backtester = cb.ChunkedSingleBacktester(datetime.datetime(day=1, month=1, year=2016),
                                                     datetime.datetime(day=1, month=1, year=2018),
                                                     [(1, 1), (4, 1), (7, 1), (10, 1)], 252, 252)

    # ! TODO: FIX! Currently failing
    # def test_get_data_chunk_non_metadata(self):
    #     """Verifying that get_data_chunk gets all specified factors from beginning date to end date.
    #     Note this is only for non-metadata factors"""
    #     factor_list = config.table_columns['fundamental'][6:] + config.table_columns['equity'][2:-1]
    #     tickers = ['AAPL', 'GOOGL', 'JNJ', 'BIP']
    #     chunk_start = su.trading_days_to_date(self.backtester.start_date, 1)
    #     chunk_end = self.backtester.chunk_end_date(chunk_start)

    #     data = self.backtester.get_data_chunk(factor_list, tickers, chunk_start, chunk_end)
    #     number_of_trading_days = len(data[factor_list[0]].index)
    #     for factor in factor_list:
    #         # Check all factors are contained in data dictionary
    #         if factor not in data.keys():
    #             self.fail(f"Queried data does not have {factor}")

    #         # Checking that start and end dates are all the same
    #         self.assertEqual(data[factor].index[0], chunk_start)
    #         self.assertEqual(data[factor].index[-1], chunk_end)

    #         # Check length is same for all
    #         self.assertEqual(len(data[factor].index), number_of_trading_days)

    def test_backtest_alpha_basic(self):
        """Basic unit test of backtest_alpha(). This test is here just to test that the data flows
        through the entire process correctly"""
        alpha = example_alpha.Alpha()
        returns, holdings_df = self.backtester.backtest(alpha)

        # No NaNs should be present in returns series
        self.assertFalse(returns.isnull().values.any())
        print(returns)

    def test_append_next_data_chunk(self):
        pass
