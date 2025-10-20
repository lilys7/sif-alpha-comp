import datetime

import pandas as pd
import pytest

# Local imports
import sif.siftools.alpha_submission_client as asc


class MockedResponse:
    def __init__(self, json_data, status_code):
        self.json_data = json_data
        self.status_code = status_code

    def json(self):
        return self.json_data


@pytest.fixture(name="start_date")
def create_start_date():
    return datetime.datetime(2019, 1, 1)


@pytest.fixture(name="end_date")
def create_end_date():
    return datetime.datetime(2020, 1, 1)


def test_server_backtest_submission_error(mocker, start_date, end_date):
    mocker.patch(
        'sif.siftools.alpha_submission_client._submit_alpha',
        return_value=MockedResponse({'message': "INVALID_SUBMISSION"}, 400)
    )
    with pytest.raises(asc.SubmissionError):
        asc.server_backtest(None, start_date, end_date)


def test_server_backtest_server_backtest_error(mocker, start_date, end_date):
    mocker.patch(
        'sif.siftools.alpha_submission_client._submit_alpha',
        return_value=MockedResponse({'message': 'CELERY_TASK_ID'}, 200)
    )
    mocker.patch(
        'sif.siftools.alpha_submission_client._get_backtest_results',
        return_value=MockedResponse({'message': 'SERVER_ERROR_MESSAGE'}, 400)
    )
    with pytest.raises(asc.ServerBacktestError):
        asc.server_backtest(None, start_date, end_date)


def test_server_backtest_success(mocker, start_date, end_date):
    returns_json = {
        '1611008821000': '-0.01',
        '1611095221000': '0.00'
    }
    holdings_json = {
        'A': {
            '1611008821000': '-0.2',
            '1611095221000': '0.5'
        },
        'B': {
            '1611008821000': '1.2',
            '1611095221000': '0.5'
        }
    }
    content = {'returns': returns_json, 'holdings': holdings_json}
    mocker.patch(
        'sif.siftools.alpha_submission_client._submit_alpha',
        return_value=MockedResponse({'message': 'CELERY_TASK_ID'}, 200)
    )
    mocker.patch(
        'sif.siftools.alpha_submission_client._get_backtest_results',
        return_value=MockedResponse(content, 200)
    )
    mocker.patch(
        'sif.siftools.alpha_submission_client.json.loads',
        side_effect=lambda x: x  # just return dictionary themselves
    )
    returns_df, holdings_df = asc.server_backtest(None, start_date, end_date)

    # Assert shapes of dataframes are correct
    assert returns_df.shape == (2, 1)
    assert holdings_df.shape == (2, 2)

    # assert dates sure were converted
    assert isinstance(returns_df.index, pd.core.indexes.datetimes.DatetimeIndex)
    assert isinstance(holdings_df.index, pd.core.indexes.datetimes.DatetimeIndex)
