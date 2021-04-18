import datetime
import random
from typing import Any, Dict

import numpy as np
import pandas as pd
import pytest

from sif.configs.config import (MBT_RESULT, SBT_RESULT, DataStruct,
                                table_columns)


@pytest.fixture(name='seed')
def set_seed() -> int:
    return 42


@pytest.fixture(name='ab_settings1')
def abstract_settings1() -> Dict[str, Any]:
    settings = {
        'start_date': datetime.datetime(2017, 1, 1),
        'end_date': datetime.datetime(2018, 12, 31),
        'universe_rebalance_dates': [(1, 1), (4, 1), (7, 1), (10, 1)],
        'max_lookback': 50,
        'delay': 1
    }
    return settings


@pytest.fixture(name='ab_settings2')
def abstract_settings2() -> Dict[str, Any]:
    settings = {
        'start_date': datetime.datetime(2017, 1, 1),
        'end_date': datetime.datetime(2018, 12, 31),
        'universe_rebalance_dates': [(2, 1), (4, 1), (6, 1), (8, 1), (10, 1), (12, 1)],
        'max_lookback': 50,
        'delay': 1
    }
    return settings


@pytest.fixture(name='fb_settings1')
def full_settings1() -> Dict[str, Any]:
    pass


@pytest.fixture(name='sample_data')
def create_data_struct(seed) -> DataStruct:
    np.random.seed(seed)
    reg_factors = set(table_columns['fundamental'] + table_columns['equity'] + ['ret'])
    meta_factors = table_columns['metadata']
    num_rows = 500
    num_tickers = 100
    tickers = [''.join(random.choice('ABCDEFGHIJKLMNOPQRSTUVXWYZ') for _ in range(4)) for _ in range(num_tickers)]

    data = {}
    for factor in reg_factors:
        data[factor] = pd.DataFrame(np.random.random((num_tickers, num_rows))).T
        data[factor].index = pd.date_range(start='2020/1/1', periods=data[factor].shape[0], freq='D')
    for factor in meta_factors:
        data[factor] = pd.Series(np.random.random(num_tickers), index=tickers)

    return data


@pytest.fixture(name='sample_sbt')
def create_single_backtest_result(seed) -> SBT_RESULT:
    np.random.seed(seed)
    num_days = 500
    num_tickers = 100
    ret = pd.Series(np.random.random(num_days))
    holdings = pd.DataFrame(np.random.random((num_days, num_tickers)))
    return ret, holdings


@pytest.fixture(name='sample_mbt')
def create_multiple_backtest_result(seed) -> MBT_RESULT:
    np.random.seed(seed)
    num_days = 500
    num_tickers = 100
    num_alphas = 10
    ret = pd.DataFrame(np.random.random((num_days, num_alphas)))
    holdings = [pd.DataFrame(np.random.random((num_days, num_tickers))) for _ in range(num_alphas)]
    return ret, holdings


@pytest.fixture(name='sample_holdings_nans')
def create_sample_holdings(seed):
    """
      date,    A,    B,    C,    D,    E
         0,  -.5,   .5,  NaN,  NaN,  NaN
         0,  NaN,  -.5,   .5,  NaN,  NaN
         0,  NaN,  NaN,  -.5,   .5,  NaN
         0,  NaN,  NaN,  NaN,  -.5,   .5,

    """
    tickers = ['A', 'B', 'C', 'D', 'E']
    holdings_df = pd.DataFrame(columns=tickers, index=list(range(len(tickers) - 1)))
    holdings_df.reset_index(inplace=True)
    holdings_df.rename({'index': 'date'}, axis=1, inplace=True)

    # Add weights to dataframe
    for i in range(1, len(tickers)):
        holdings_df.loc[i - 1, tickers[i]] = .5
        holdings_df.loc[i - 1, tickers[i - 1]] = -.5

    return holdings_df
