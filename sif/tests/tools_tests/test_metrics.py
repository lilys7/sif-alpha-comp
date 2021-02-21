import numpy as np
import pandas as pd
import pytest

from sif.siftools import metrics


@pytest.fixture(name="test_closings")
def create_test_closings():
    return pd.DataFrame(
        np.array([
            [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1],
            [2, 1.1, 0.9, 1.25, 0.75, 1.5, 0.5, 1.75, 0.25, 1, 0, -1],
            [4, 1.21, 0.81, 1.5625, 0.5625, 2.25, 0.25, 3.0625, 0.0625, 1, 0, 1],
            [8, 1.331, 0.729, 1.953125, 0.421875, 3.375,
                0.125, 5.359375, 0.015625, 1, 0, -1],
            [16, 1.4641, 0.6561, 2.44140625, 0.31640625, 5.0625,
                0.0625, 9.37890625, 0.00390625, 1, 0, 1],
            [32, 1.61051, 0.59049, 3.051757813, 0.237304688, 7.59375,
                0.03125, 16.41308594, 0.000976563, 1, 0, -1],
            [64, 1.771561, 0.531441, 3.814697266, 0.177978516,
                11.390625, 0.015625, 28.72290039, 0.000244141, 1, 0, 1],
            [128, 1.9487171, 0.4782969, 4.768371582, 0.133483887, 17.0859375, 0.0078125, 50.26507568, 6.10352e-05, 1, 0, -1],  # noqa: E501
            [256, 2.14358881, 0.43046721, 5.960464478, 0.100112915, 25.62890625, 0.00390625, 87.96388245, 1.52588e-05, 1, 0, 1],  # noqa: E501
            [512, 2.357947691, 0.387420489, 7.450580597, 0.075084686, 38.44335938, 0.001953125, 153.9367943, 3.8147e-06, 1, 0, -1]  # noqa: E501
        ]),
        columns=['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L']
    )


@pytest.fixture(name="test_returns")
def create_test_returns():
    return pd.DataFrame(
        np.array([
            [np.nan, np.nan, np.nan, np.nan, np.nan, np.nan,
                np.nan, np.nan, np.nan, np.nan, np.nan, np.nan],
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


@pytest.fixture(name="test_holdings")
def create_test_holdings():
    return pd.DataFrame(
        np.array([
            [.1, .2, .3, .4, 0, 0, 0, 0, -.4, -.3, -.2, -.1],
            [.1, .2, .3, .4, 0, 0, 0, 0, -.4, -.3, -.2, -.1],
            [.1, .2, .3, .4, 0, 0, 0, 0, -.4, -.3, -.2, -.1],
            [0, .1, .2, .3, .3, .1, -.1, -.3, -.3, -.2, -.1, 0],
            [.1, .2, .3, .4, 0, 0, 0, 0, -.4, -.3, -.2, -.1],
            [-.1, -.2, -.3, -.4, 0, 0, 0, 0, .4, .3, .2, .1],
            [.1, .2, .2, .2, .2, .1, -.1, -.2, -.2, -.2, -.2, -.1],
            [.1, .2, .2, .2, .2, .1, -.1, -.2, -.2, -.2, -.2, -.1],
            [.1, .2, .3, .4, 0, 0, 0, 0, -.4, -.3, -.2, -.1],
            [0, 0, 0, 0, 0, 1, -1, 0, 0, 0, 0, 0]
        ]),
        columns=['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L']
    )


def test_grouped_daily_returns(test_closings, seed):
    # Fake equal weighting of 100% for each holding
    ones_portfolio = pd.DataFrame(np.ones_like(test_closings)[
                                  1:])  # Should holdings be (m-1) x n?

    # Create groups containing 1, 2, 3, and 4 unique values
    one_group = np.array([1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1])
    two_groups = np.array([1, 2, 1, 2, 1, 2, 1, 2, 1, 2, 1, 2])
    three_groups = np.array([1, 2, 3, 1, 2, 3, 1, 2, 3, 1, 2, 3])
    four_groups = np.array([1, 2, 3, 4, 1, 2, 3, 4, 1, 2, 3, 4])

    one_returns = metrics.grouped_daily_returns(
        ones_portfolio, test_closings, one_group)
    two_returns = metrics.grouped_daily_returns(
        ones_portfolio, test_closings, two_groups)
    three_returns = metrics.grouped_daily_returns(
        ones_portfolio, test_closings, three_groups)
    four_returns = metrics.grouped_daily_returns(
        ones_portfolio, test_closings, four_groups)

    # Check that outputs are the correct exact values according to example returns
    assert one_returns.shape == (9, 1)
    assert one_returns.columns.tolist() == [1]
    np.testing.assert_allclose(one_returns.mean(), [-1])

    assert two_returns.shape == (9, 2)
    assert two_returns.columns.tolist() == [1, 2]
    np.testing.assert_allclose(two_returns.mean(), [-0.6, -0.4], atol=1e-7)

    assert three_returns.shape == (9, 3)
    assert three_returns.columns.tolist() == [1, 2, 3]
    np.testing.assert_allclose(three_returns.mean(), [
                               0.75, 0.6, -2.35], atol=1e-7)

    assert four_returns.shape == (9, 4)
    assert four_returns.columns.tolist() == [1, 2, 3, 4]
    np.testing.assert_allclose(four_returns.mean(), [
                               0, .6, -.6, -1], atol=1e-7)

    # Change some values to nan, and all values to nan, check that function does not produce errors
    np.random.seed(seed)
    rand_mask = np.random.random(test_closings.shape) < .5
    some_nan = test_closings.copy()
    some_nan[rand_mask] = np.nan
    all_nan = np.full_like(test_closings, np.nan)

    some_nan_returns = metrics.grouped_daily_returns(
        ones_portfolio, some_nan, three_groups)
    all_nan_returns = metrics.grouped_daily_returns(
        ones_portfolio, all_nan, three_groups)

    assert some_nan_returns.shape == (9, 3)
    assert all_nan_returns.shape == (9, 3)

    assert some_nan_returns.isna().sum().sum() == 0
    assert all_nan_returns.isna().sum().sum() == 0
    assert all_nan_returns.sum().sum() == 0


def test_long_short_count(test_holdings, seed):
    lcount = metrics.long_count(test_holdings)
    scount = metrics.short_count(test_holdings)
    # Test holdings are symmetrical
    correct = np.array([4, 4, 4, 5, 4, 4, 6, 6, 4, 1])

    np.testing.assert_array_equal(lcount, correct)
    np.testing.assert_array_equal(scount, correct)

    np.random.seed(seed)
    rand_mask = np.random.random(test_holdings.shape) < .5
    some_nan = test_holdings.copy()
    some_nan[rand_mask] = np.nan
    all_nan = pd.DataFrame(np.full_like(
        test_holdings, np.nan), columns=test_holdings.columns)

    some_nan_long = metrics.long_count(some_nan)
    some_nan_short = metrics.short_count(some_nan)
    all_nan_long = metrics.long_count(all_nan)
    all_nan_short = metrics.short_count(all_nan)

    assert some_nan_long.isna().sum() == 0
    assert some_nan_short.isna().sum() == 0
    assert all_nan_long.isna().sum() == 0
    assert all_nan_short.isna().sum() == 0

    assert all(some_nan_long <= correct)
    assert all(some_nan_short <= correct)
    assert all_nan_long.sum() == 0
    assert all_nan_short.sum() == 0


def test_alpha_beta(seed):
    x = np.linspace(1, 5, 100)

    assert metrics.alpha_and_beta(x, x) == (0.0, 1.0)
    assert metrics.alpha_and_beta(x, x*-1) == (0.0, -1.0)
    np.testing.assert_almost_equal(metrics.beta(x, x[::-1]), -1.0)
    np.random.seed(seed)
    for _ in range(30):
        alpha, beta = np.random.random(2)*10
        np.testing.assert_almost_equal(
            metrics.alpha_and_beta(x*beta + alpha, x), (alpha, beta))

    np.random.seed(seed)
    rand_mask = np.random.random(x.shape) < .5
    some_nan = x.copy()
    some_nan[rand_mask] = np.nan
    all_nan = np.full_like(x, np.nan)

    # Some nan and all nan should both produce nan values for alpha and beta
    assert pd.Series(metrics.alpha_and_beta(x, some_nan)).isna().sum() == 2
    assert pd.Series(metrics.alpha_and_beta(x, all_nan)).isna().sum() == 2


def test_max_dd(seed):
    # Some edge cases
    assert metrics.max_drawdown([]) == 0
    assert metrics.max_drawdown([1, 1, 1]) == 0
    np.testing.assert_almost_equal(
        metrics.max_drawdown([-.1, -.1, -.1], True), (.271, 0, 2))
    np.testing.assert_almost_equal(metrics.max_drawdown(
        [.1, -.1, -.1, -.1], True), (.271, 0, 3))
    np.testing.assert_almost_equal(
        metrics.max_drawdown([.1, -.1, -.1, -.1, .1], True), (.271, 0, 3)
    )

    true_test = np.array([-0.8, -0.1,  0.4, -0.1,  0.3, -0.6,  0.2,  0.8, -0.5,  0.6, -0.1,
                          -0.3, -0.5, -0.2,  0.8, -0.4,  0.2,  0.5,  0.3, -0.6])
    np.testing.assert_almost_equal(
        metrics.max_drawdown(true_test, True), (.748, 9, 13))

    np.random.seed(seed)
    x = (np.random.random(20) * 2) - 1  # Random [-1, 1]
    rand_mask = np.random.random(x.shape) < .5
    some_nan = x.copy()
    some_nan[rand_mask] = np.nan
    all_nan = np.full_like(x, np.nan)

    some_nan_dd = metrics.max_drawdown(some_nan)
    all_nan_dd = metrics.max_drawdown(all_nan)
    assert not np.isnan(some_nan_dd) and isinstance(
        some_nan_dd, float) and some_nan_dd > 0
    assert all_nan_dd == 0


def test_sharpe_ratio(seed):
    np.random.seed(seed)
    x = np.random.random(100)
    x = (x - x.mean()) / x.std()  # Normalize to std = 1, mean = 0
    for _ in range(30):
        std, mean = np.random.random(2) * 10
        sharpe = mean/std
        np.testing.assert_almost_equal(
            metrics.sharpe_ratio(x*std + mean), sharpe)

    rand_mask = np.random.random(x.shape) < .5
    some_nan = x.copy()
    some_nan[rand_mask] = np.nan
    all_nan = np.full_like(x, np.nan)

    assert not pd.isna(metrics.sharpe_ratio(some_nan))
    assert pd.isna(metrics.sharpe_ratio(all_nan))


def test_sortino_ratio(seed):
    np.random.seed(seed)
    x = np.random.random(100)
    x = (x - x.mean()) / x.std()  # Normalize to std = 1, mean = 0
    for _ in range(10):
        std, mean = np.random.random(2) * 10
        sharpe = mean/std
        temp = x*std + mean
        np.testing.assert_almost_equal(
            sharpe, metrics.sortino_ratio(temp, temp.max()))
        assert metrics.sortino_ratio(temp, temp.mean()) >= sharpe
        assert np.isnan(metrics.sortino_ratio(temp, temp.min()))

    true_test = np.array(
        [3., 6., 2., 5., 4., 1., 0, 1., 3., -1., -1., -3., -5., -2., -8., -2., -1.]
    )

    np.testing.assert_almost_equal(
        metrics.sortino_ratio(true_test), 0.0498028695)
    np.testing.assert_almost_equal(
        metrics.sortino_ratio(true_test, -3), 0.0572546192)
    np.testing.assert_almost_equal(
        metrics.sortino_ratio(true_test, -4), 0.0784313725)
    np.testing.assert_almost_equal(
        metrics.sortino_ratio(true_test, 2), 0.0442257522)
    # No values less than target
    assert np.isnan(metrics.sortino_ratio(true_test, -10))
    assert np.isnan(metrics.sortino_ratio(true_test, -7))  # Downside std is 0

    rand_mask = np.random.random(x.shape) < .5
    some_nan = x.copy()
    some_nan[rand_mask] = np.nan
    all_nan = np.full_like(x, np.nan)

    assert not pd.isna(metrics.sortino_ratio(some_nan))
    assert pd.isna(metrics.sortino_ratio(all_nan))


def test_calmar_ratio(seed):
    np.random.seed(seed)
    for _ in range(10):
        x = (np.random.random(100) * 2) - 1  # Random [-1, 1]
        mu = x.mean() * 252
        dd = metrics.max_drawdown(x)
        np.testing.assert_almost_equal(metrics.calmar_ratio(x) * dd, mu)

    for _ in range(5):
        x = (np.random.random(100) * 2) - 1
        rand_mask = np.random.random(x.shape) < .5
        x[rand_mask] = np.nan
        mu = x[~rand_mask].mean() * 252
        dd = metrics.max_drawdown(x)
        if dd == 0:
            assert metrics.calmar_ratio(x) == 0
            continue
        np.testing.assert_almost_equal(metrics.calmar_ratio(x) * dd, mu)

    all_nan = np.full(100, np.nan)
    all_positive = np.random.random(100)
    assert metrics.calmar_ratio(all_nan) == 0
    # Drawdown == 0 for all positive returns
    assert metrics.calmar_ratio(all_positive) == 0


def test_information_ratio(seed):
    np.random.seed(seed)
    for _ in range(10):
        x = (np.random.random(100) * 2) - 1  # Random [-1, 1]
        y = (np.random.random(100) * 2) - 1  # Random [-1, 1]
        diff = x - y
        mean, std = diff.mean(), diff.std()
        np.testing.assert_almost_equal(
            metrics.information_ratio(x, y) * std, mean)

    for _ in range(5):
        x = (np.random.random(100) * 2) - 1  # Random [-1, 1]
        y = (np.random.random(100) * 2) - 1  # Random [-1, 1]
        rand_mask = np.random.random(x.shape) < .5
        x[rand_mask] = np.nan
        y[rand_mask] = np.nan
        diff = x - y
        mean, std = diff[~rand_mask].mean(), diff[~rand_mask].std()
        if std == 0:
            assert metrics.information_ratio(x, y) == 0
            continue
        np.testing.assert_almost_equal(
            metrics.information_ratio(x, y) * std, mean)


def test_tail_ratio(seed):
    pass


def test_market_capture_ratio(seed):
    pass
