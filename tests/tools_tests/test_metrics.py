import pytest
import pandas as pd
import numpy as np

from siftools import metrics


@pytest.fixture(name="test_closings")
def test_closings():
    return pd.DataFrame(
        np.array([
            [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1],
            [2, 1.1, 0.9, 1.25, 0.75, 1.5, 0.5, 1.75, 0.25, 1, 0, -1],
            [4, 1.21, 0.81, 1.5625, 0.5625, 2.25, 0.25, 3.0625, 0.0625, 1, 0, 1],
            [8, 1.331, 0.729, 1.953125, 0.421875, 3.375, 0.125, 5.359375, 0.015625, 1, 0, -1],
            [16, 1.4641, 0.6561, 2.44140625, 0.31640625, 5.0625, 0.0625, 9.37890625, 0.00390625, 1, 0, 1],
            [32, 1.61051, 0.59049, 3.051757813, 0.237304688, 7.59375, 0.03125, 16.41308594, 0.000976563, 1, 0, -1],
            [64, 1.771561, 0.531441, 3.814697266, 0.177978516, 11.390625, 0.015625, 28.72290039, 0.000244141, 1, 0, 1],
            [128, 1.9487171, 0.4782969, 4.768371582, 0.133483887, 17.0859375, 0.0078125, 50.26507568, 6.10352e-05, 1, 0, -1],
            [256, 2.14358881, 0.43046721, 5.960464478, 0.100112915, 25.62890625, 0.00390625, 87.96388245, 1.52588e-05, 1, 0, 1],
            [512, 2.357947691, 0.387420489, 7.450580597, 0.075084686, 38.44335938, 0.001953125, 153.9367943, 3.8147e-06, 1, 0, -1]
        ]),
        columns=['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L']
    )


@pytest.fixture(name="test_returns")
def test_returns():
    return pd.DataFrame(
        np.array([
            [np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan],
            [1, 0.1, -0.1, 0.25, -0.25, 0.5, -0.5, 0.75, -0.75, 0, 0, -2],
            [1, 0.1, -0.1, 0.25, -0.25, 0.5, -0.5, 0.75, -0.75, 0, 0, -2],
            [1, 0.1, -0.1, 0.25, -0.25, 0.5, -0.5, 0.75, -0.75, 0, 0, -2],
            [1, 0.1, -0.1, 0.25, -0.25, 0.5, -0.5, 0.75, -0.75, 0, 0, -2],
            [1, 0.1, -0.1, 0.25, -0.25, 0.5, -0.5, 0.75, -0.75, 0, 0, -2],
            [1, 0.1, -0.1, 0.25, -0.25, 0.5, -0.5, 0.75, -0.75, 0, 0, -2],
            [1, 0.1, -0.1, 0.25, -0.25, 0.5, -0.5, 0.75, -0.75, 0, 0, -2],
            [1, 0.1, -0.1, 0.25, -0.25, 0.5, -0.5, 0.75, -0.75, 0, 0, -2],
            [1, 0.1, -0.1, 0.25, -0.25, 0.5, -0.5, 0.75, -0.75, 0, 0, -2]
        ]),
        columns=['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L']
    )


def test_grouped_daily_returns(test_closings, seed):
    ones_portfolio = pd.DataFrame(np.ones_like(test_closings)[1:])
    one_group = np.array([1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1])
    two_groups = np.array([1, 2, 1, 2, 1, 2, 1, 2, 1, 2, 1, 2])
    three_groups = np.array([1, 2, 3, 1, 2, 3, 1, 2, 3, 1, 2, 3])
    four_groups = np.array([1, 2, 3, 4, 1, 2, 3, 4, 1, 2, 3, 4])

    one_returns = metrics.grouped_daily_returns(ones_portfolio, test_closings, one_group)
    two_returns = metrics.grouped_daily_returns(ones_portfolio, test_closings, two_groups)
    three_returns = metrics.grouped_daily_returns(ones_portfolio, test_closings, three_groups)
    four_returns = metrics.grouped_daily_returns(ones_portfolio, test_closings, four_groups)

    assert one_returns.shape == (9, 1)
    assert one_returns.columns.tolist() == [1]
    np.testing.assert_allclose(one_returns.mean(), [-1])

    assert two_returns.shape == (9, 2)
    assert two_returns.columns.tolist() == [1, 2]
    np.testing.assert_allclose(two_returns.mean(), [-0.6, -0.4], atol=1e-7)

    assert three_returns.shape == (9, 3)
    assert three_returns.columns.tolist() == [1, 2, 3]
    np.testing.assert_allclose(three_returns.mean(), [0.75, 0.6, -2.35], atol=1e-7)

    assert four_returns.shape == (9, 4)
    assert four_returns.columns.tolist() == [1, 2, 3, 4]
    np.testing.assert_allclose(four_returns.mean(), [0, .6, -.6, -1], atol=1e-7)

    np.random.seed(seed)
    rand_mask = np.random.random(test_closings.shape) < 0
    some_nan = test_closings.copy()
    some_nan[rand_mask] = np.nan
    all_nan = np.full_like(test_closings, np.nan)

    some_nan_returns = metrics.grouped_daily_returns(ones_portfolio, some_nan, three_groups)
    all_nan_returns = metrics.grouped_daily_returns(ones_portfolio, all_nan, three_groups)

    assert some_nan_returns.shape == (9, 3)
    assert all_nan_returns.shape == (9, 3)

    assert some_nan_returns.isna().sum().sum() == 0
    assert all_nan_returns.isna().sum().sum() == 0
    assert all_nan_returns.sum().sum() == 0
