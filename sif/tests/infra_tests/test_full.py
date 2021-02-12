import datetime

import pytest

from sif.sifinfra.backtesters.full_backtesters import FullSingleBacktester


def test_initializer():
    bad_size = {'start_date': datetime.datetime(2018, 1, 1),
                'end_date': datetime.datetime(2018, 12, 31),
                'universe_rebalance_dates': [(1, 1)],
                'max_lookback': 50,
                'delay': 1,
                'universe_size': 0,
                'factors': ['close']}
    bad_factor = {'start_date': datetime.datetime(2018, 1, 1),
                  'end_date': datetime.datetime(2018, 12, 31),
                  'universe_rebalance_dates': [(1, 1)],
                  'max_lookback': 50,
                  'delay': 1,
                  'universe_size': 1,
                  'factors': ['close', 'BAD_FACTOR_NAME']}

    with pytest.raises(AttributeError):
        FullSingleBacktester(**bad_size)

    with pytest.raises(AttributeError):
        FullSingleBacktester(**bad_factor)
