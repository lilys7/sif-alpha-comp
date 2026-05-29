import pytest

from sif.siflive.execution_apis.alpaca_execution_api import AlpacaExecutionAPI
from sif.tests.live_tests.mock_alpaca_api import MockAlpacaAPI


class MockOrder:
    symbol = 'AAPL'
    qty = '1'
    side = 'sell'
    type = 'market'
    time_in_force = 'day'
    created_at = None


class MockTimestamp:
    def to_pydatetime(self):
        return None


class MockPosition:
    def __init__(self, symbol):
        self.symbol = symbol
        self.market_value = '100.0'
        self.qty = '1'
        self.avg_entry_price = '100.0'
        self.lastday_price = '100.0'
        self.unrealized_pl = '0.0'
        self.side = 'long'


class MockPositionOrder:
    symbol = 'AAPL'
    created_at = MockTimestamp()


class MockClosePositionAPI(MockAlpacaAPI):
    def __init__(self):
        super().__init__(cash=5000.0, equity=90000.0)
        self.list_positions_calls = 0
        self.list_orders_calls = 0
        self.submit_order_calls = 0

    def list_positions(self):
        self.list_positions_calls += 1
        return [MockPosition('AAPL'), MockPosition('MSFT')]

    def list_orders(self, status, limit):
        self.list_orders_calls += 1
        return [MockPositionOrder()]

    def submit_order(self, symbol, qty, side, type, time_in_force):
        self.submit_order_calls += 1
        return MockOrder()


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


def test_close_position_uses_supplied_current_quantity_cache():
    mocked_api = MockClosePositionAPI()
    execution_api = AlpacaExecutionAPI(api_initializer=mocked_api)

    remaining_quantity = execution_api.close_position_if_necessary(
        'AAPL',
        5,
        'sell',
        current_quantities={'AAPL': 2},
    )

    assert remaining_quantity == 3
    assert mocked_api.submit_order_calls == 1
    assert mocked_api.list_positions_calls == 0


def test_get_all_positions_fetches_order_history_once():
    mocked_api = MockClosePositionAPI()
    execution_api = AlpacaExecutionAPI(api_initializer=mocked_api)

    positions = execution_api.get_all_positions()

    assert [position.symbol for position in positions] == ['AAPL', 'MSFT']
    assert mocked_api.list_positions_calls == 1
    assert mocked_api.list_orders_calls == 1
