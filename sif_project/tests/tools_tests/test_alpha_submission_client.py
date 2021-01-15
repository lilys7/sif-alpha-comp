import datetime
import pytest
import pandas as pd

# Local imports
from sif_project.siftools.abstractalpha import AbstractAlpha
import sif_project.siftools.alpha_submission_client as asc


class TestBenchmarkAlpha(AbstractAlpha):
    def __init__(self):
        self.name = 'Benchmark'
        self.lookback = 252
        self.factor_list = ['close']
        self.universe_size = 500

    def generate_day(self, day, data):
        import numpy as np
        """
        Portfolio holding equally weighted stocks
        """
        factor = np.full_like(data['close'][day], 1)

        return factor / sum(factor)


@pytest.fixture(name="start_date")
def create_start_date():
    return datetime.datetime(2019, 1, 1)


@pytest.fixture(name="end_date")
def create_end_date():
    return datetime.datetime(2020, 1, 1)


def test_submission_backtest_success(start_date, end_date):
    alpha = TestBenchmarkAlpha()
    returns_df, holdings_df = asc.server_backtest(alpha, start_date, end_date)

    assert type(returns_df) == pd.DataFrame
    assert type(holdings_df) == pd.DataFrame
    assert 'ret' in returns_df.columns


def test_submission_backtest_submission_fail(start_date, end_date):
    alpha = TestBenchmarkAlpha()
    with pytest.raises(asc.SubmissionError):
        asc.server_backtest(None, start_date, end_date)

    with pytest.raises(asc.SubmissionError):
        asc.server_backtest(alpha, None, end_date)

    with pytest.raises(asc.SubmissionError):
        asc.server_backtest(alpha, start_date, end_date)
