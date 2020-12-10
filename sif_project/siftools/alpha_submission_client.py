import requests
import dill
import base64
import time
import json

# Local imports
from sif_project.siftools.abstractalpha import AbstractAlpha
from sif_project.configs.config import Date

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
    submit_resp = _submit_alpha(alpha, start_date, end_date)

    # On successful submit
    if submit_resp.status_code == 200:
        # Get results of server backtest
        get_resp = _get_backtest_results(submit_resp.json()['message'])
        contents = get_resp.json()

        # On successful get request return returns, holdings
        if get_resp.status_code == 200:
            # TODO: return prettier dataframes
            return json.loads(contents['returns']), json.loads(contents['holdings'])
        else:
            raise ServerBacktestError(contents['message'])
    else:
        raise SubmissionError(submit_resp.json()['message'])


def _submit_alpha(
    alpha: AbstractAlpha,
    start_date: Date,
    end_date: Date,
):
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
    get_resp = requests.get(BACKTEST_ENDPOINT_URL, {'id': task_id, 'json': True})
    # If get request is successful keep making a request until backtest is not in progress
    if get_resp.status_code == 200:
        # TODO: Get meta information about exact progress amount on task
        while get_resp.json().get('status') == 'PROGRESS':
            time.sleep(1)
            get_resp = requests.get(BACKTEST_ENDPOINT_URL, {'id': task_id, 'json': True})
    return get_resp
