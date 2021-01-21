import base64
import datetime
import json
import time

import dill
import pandas as pd
import requests

from sif.configs.config import Date
# Local imports
from sif.siftools.abstractalpha import AbstractAlpha

BACKTEST_ENDPOINT_URL = "http://142.93.116.14:5656/backtest/validate"


class SubmissionError(Exception):
    def __init__(self, message):
        self.message = message

    def __str__(self):
        return f'SubmissionError: {self.message}'


class ServerBacktestError(Exception):
    def __init__(self, message):
        self.message = message

    def __str__(self):
        return f'SubmissionError: {self.message}'


def server_backtest(
    alpha: AbstractAlpha,
    start_date: Date,
    end_date: Date,
):
    """Submit your alpha to run a backtest on the server

    Args:
        alpha: Alpha object that will run on server backtest
        start_date: (datetime) start date of backtest
        end_date: (datetime) end date of backtest

    Returns:
        returns_df, holdings_df: tuple of dataframes with daily returns and holdings of alpha from backtest

    Raises:
        SubmissionError: Error occurred when submitting alpha
        ServerBacktestError: Error occurred on the server when starting backtest or during backtest.
    """
    submit_resp = _submit_alpha(alpha, start_date, end_date)

    # On successful submit
    if submit_resp.status_code == 200:
        # Get results of server backtest
        get_resp = _get_backtest_results(submit_resp.json()['message'])
        contents = get_resp.json()

        # On successful get request return returns, holdings
        if get_resp.status_code == 200:
            returns_df = returns_json_to_df(json.loads(contents['returns']))
            holdings_df = holdings_json_to_df(json.loads(contents['holdings']))
            return returns_df, holdings_df
        else:
            raise ServerBacktestError(contents['message'])
    else:
        raise SubmissionError(submit_resp.json()['message'])


def _submit_alpha(
    alpha: AbstractAlpha,
    start_date: Date,
    end_date: Date,
):
    """Sends alpha to server in json dictionary using a post request"""
    # Preparing alpha by pickling and converting to base64
    alpha_base64_str = base64.b64encode(dill.dumps(alpha)).decode('utf-8')

    # Send post request to backtest endpoint with alpha, start_date, and end_date
    json_data = {
        'alpha': alpha_base64_str,
        'start_date': start_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'end_date': end_date.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    resp = requests.post(BACKTEST_ENDPOINT_URL, json=json_data)

    return resp


def _get_backtest_results(task_id: str):
    """Retries server with a get requests every 2 seconds until backtest finishes (either successfully
    or errors out)

    Args:
        task_id: Given celery task id of backtest

    Returns:
        get_resp: Response from get request
    """
    get_resp = requests.get(BACKTEST_ENDPOINT_URL, {'id': task_id, 'json': True})

    # If get request is successful keep making a request until backtest is not in progress
    if get_resp.status_code == 200:
        # TODO: Get meta information about exact progress amount on task
        while get_resp.json().get('status') == 'PROGRESS':
            time.sleep(2)
            get_resp = requests.get(BACKTEST_ENDPOINT_URL, {'id': task_id, 'json': True})
    return get_resp


def returns_json_to_df(returns_json):
    """Converts returns json from a successful backtest to returns dataframe

    Args:
        returns_json: dictionary with string keys of datetimes in epoch milliseconds and string values of returns

    Returns:
        df: returns DataFrame
    """
    # Convert all dates from unix epoch time in milliseconds to datetime
    dates = [datetime.datetime.fromtimestamp(int(date) / 1000.0) for date in list(returns_json.keys())]

    # Create dataframe
    df = pd.DataFrame(index=dates, columns=['ret'])
    for str_date, ret in returns_json.items():
        date = datetime.datetime.fromtimestamp(int(str_date) / 1000.0)
        df.loc[date]['ret'] = float(ret)
    return df


def holdings_json_to_df(holdings_json):
    """Converts holdings json from a successful backtest to holdings dataframe

        Args:
            holdings_json: dictionary with string keys of ticker and string values of dictionary from string
            datetimes in epoch milliseconds to string values of returns.

        Returns:
            df: holdings DataFrame with columns as tickers and index datetimes
        """
    # Get dates used in backtest (This assumes the dates for ticker is the same)
    tickers = list(holdings_json)
    dates = [datetime.datetime.fromtimestamp(int(date) / 1000.0) for date in list(holdings_json[tickers[0]].keys())]

    # Add weights for each ticker to DataFrame
    df = pd.DataFrame(index=dates)
    for ticker, weights in holdings_json.items():
        df[ticker] = pd.to_numeric(pd.Series(weights.values(), index=dates))

    return df
