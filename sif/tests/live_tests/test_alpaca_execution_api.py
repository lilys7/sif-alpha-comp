import pytest
from sif.tests.live_tests.mock_alpaca_api import MockAlpacaAPI
from sif.siflive.execution_apis.alpaca_execution_api import AlpacaExecutionAPI


# Things to test
# check enough cash method

@pytest.fixture(name="mocked_alpaca_api")
def create_mocked_api_class():
    mocked_api = MockAlpacaAPI(cash=5000.0, equity=90000.0)
    return AlpacaExecutionAPI(api_initializer=mocked_api)


def test_get_account(mocked_alpaca_api):
    assert mocked_alpaca_api.get_account_balance() == {'cash': 5000.0, 'equity': 90000.0}


def test_check_enough_cash(mocked_alpaca_api):
    with pytest.raises(ValueError):
        # Cannot buy $50,000 of some ticker with only $5000 in cash
        mocked_alpaca_api.check_enough_cash_for_order('TICKER', 100)
