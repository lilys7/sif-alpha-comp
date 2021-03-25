import datetime
import os
import pickle
from typing import Any, Dict

import numpy as np
import pandas as pd
import pytest

from sif.configs.config import table_columns
from sif.sifinfra.sample_alpha_pool.momentum_long import Alpha
from sif.siftools import abstractalpha
from sif.siftools.backtesters import abstractbacktester as ab

ab.AbstractBacktester.__abstractmethods__ = set()
THIS_DIR = os.path.dirname(os.path.abspath(__file__))


@pytest.fixture(name='ab_backtester')
def abstract_object(mocker, ab_settings1) -> ab.AbstractBacktester:
    mocker.patch(
        'sif.siftools.backtesters.abstractbacktester.su.get_trading_days',
        return_value=pickle.load(open(os.path.join(THIS_DIR, 'trading_days.pkl'), 'rb'))
    )

    backtester = ab.AbstractBacktester(**ab_settings1)
    return backtester


def test_initializer(mocker, ab_settings1: Dict[str, Any], ab_settings2: Dict[str, Any]):
    mocker.patch(
        'sif.siftools.backtesters.abstractbacktester.su.get_trading_days',
        return_value=pickle.load(open(os.path.join(THIS_DIR, 'trading_days.pkl'), 'rb'))
    )

    backtester1 = ab.AbstractBacktester(**ab_settings1)
    backtester2 = ab.AbstractBacktester(**ab_settings2)
    backtester3 = ab.AbstractBacktester(**ab_settings1, local_data=(backtester1.trading_days, 10))

    assert len(backtester1.all_rebalance_dates) == 8
    assert len(backtester2.all_rebalance_dates) == 13
    assert tuple(backtester3.loaded_data) == (10,)
    assert backtester1.trading_days.equals(backtester2.trading_days)
    assert backtester1.trading_days.equals(backtester3.trading_days)


def test_exceptions_raised(ab_backtester: ab.AbstractBacktester):
    bad_dates = {'start_date': datetime.datetime(2018, 12, 31),
                 'end_date': datetime.datetime(2018, 1, 1),
                 'universe_rebalance_dates': [(1, 1)],
                 'max_lookback': 50}
    bad_lookback = {'start_date': datetime.datetime(2018, 1, 1),
                    'end_date': datetime.datetime(2018, 12, 31),
                    'universe_rebalance_dates': [(1, 1)],
                    'max_lookback': -50}

    with pytest.raises(AttributeError):
        ab.AbstractBacktester(**bad_dates)

    with pytest.raises(AttributeError):
        ab.AbstractBacktester(**bad_lookback)

    with pytest.raises(NotImplementedError):
        ab_backtester.backtest(None)


def test_get_settings(ab_settings1: Dict[str, Any], ab_backtester: ab.AbstractBacktester):
    assert ab_backtester.settings == ab_settings1


def test_save_and_load(ab_backtester: ab.AbstractBacktester, tmpdir):
    ab_backtester.save_local(os.path.join(tmpdir, 'data.npy'))
    loaded_ab = ab.AbstractBacktester.from_local(os.path.join(tmpdir, 'data.npy'))

    assert ab_backtester.start_date == loaded_ab.start_date
    assert ab_backtester.end_date == loaded_ab.end_date
    assert ab_backtester.universe_rebalance_dates == loaded_ab.universe_rebalance_dates
    assert all(ab_backtester.all_rebalance_dates == loaded_ab.all_rebalance_dates)
    assert ab_backtester.max_lookback == ab_backtester.max_lookback
    assert ab_backtester.trading_days.equals(loaded_ab.trading_days)


def test_partition_universe(sample_data: Dict[str, Any], seed: int):
    np.random.seed(seed)
    sample_size = .5
    col_sample = np.random.choice(np.arange(100), int(sample_size * 100), replace=False)
    sample_nums = np.random.choice(
        np.arange(len(sample_data)), int(len(sample_data) * sample_size), replace=False
    )
    sample_factors = list(pd.Series(list(sample_data.keys())).iloc[sample_nums].values)
    # Partition always grabs 'ret'. Do we really want that behavior?
    sample_factors = list(set(sample_factors + ['ret']))
    data_parition = ab.AbstractBacktester.partition_universe(
        sample_data, col_sample, sample_factors
    )

    assert set(sample_factors) == set(data_parition.keys())
    for factor in data_parition.keys():
        assert len(col_sample) == data_parition[factor].shape[-1]


def test_partition_daily(sample_data: Dict[str, Any], seed: int):
    np.random.seed(seed)
    sample_size = 20
    sample_days = np.random.choice(np.arange(100, 400), sample_size, replace=False)
    sample_lookbacks = np.random.choice(np.arange(100), sample_size, replace=False)

    for day, lookback in zip(sample_days, sample_lookbacks):
        output = ab.AbstractBacktester.partition_daily(sample_data, day, lookback, 1)
        for factor in sample_data.keys():
            if factor in table_columns['metadata']:
                np.testing.assert_equal(output[factor], sample_data[factor])
            else:
                assert output[factor].shape[0] == lookback + 1


def test_save_load():
    try:
        a = abstractalpha.AbstractAlpha()
        a.int_attribute = 1.
        a.str_attribute = "asdf"
        a.list_attribute = [1, 2, 3]
        a.numpy_attribute = np.zeros(500)
        a.pd_attribute = pd.DataFrame()

        a.save('./test_save.pkl')

        loaded_a = abstractalpha.AbstractAlpha.load('./test_save.pkl')

        assert loaded_a.int_attribute == a.int_attribute
        assert loaded_a.str_attribute == a.str_attribute
        assert loaded_a.list_attribute == a.list_attribute
        assert np.array_equal(loaded_a.numpy_attribute, a.numpy_attribute)
        assert loaded_a.pd_attribute.equals(a.pd_attribute)

    finally:
        if os.path.isfile('./test_save.pkl'):
            os.remove('./test_save.pkl')


def test_save_load_subclass():
    try:
        a = Alpha()
        a.new_attr = "new attribute"

        a.save('./momentum_long_alpha.pkl')

        loaded_alpha = Alpha.load('./momentum_long_alpha.pkl')
        assert a.new_attr == loaded_alpha.new_attr
        assert isinstance(loaded_alpha, Alpha)

    finally:
        if os.path.isfile('./momentum_long_alpha.pkl'):
            os.remove('./momentum_long_alpha.pkl')
