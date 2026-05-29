import pytest

from sif.siflive.execution_apis.abstract_execution_api import \
    AbstractExecutionAPI
from sif.siflive.order import Order
from sif.siflive.portfolio import MissingAPIKeyError, Portfolio
from sif.siflive.position import Position


class FakeExecutionAPI(AbstractExecutionAPI):
    def __init__(self, api_public_key=None, api_secret_key=None, paper=True):
        self.positions = [
            Position(
                symbol='AAPL',
                value=1000.0,
                quantity=10,
                last_updated=None,
                buy_price=100.0,
                current_price=100.0,
                gain=0.0,
                side='long',
            ),
            Position(
                symbol='MSFT',
                value=1000.0,
                quantity=10,
                last_updated=None,
                buy_price=100.0,
                current_price=100.0,
                gain=0.0,
                side='long',
            ),
        ]
        self.get_all_positions_calls = 0
        self.submitted_orders = []

    def get_account_balance(self):
        return {'cash': 5000.0, 'equity': 5000.0}

    def submit_order(self, symbol, order_type, time_in_force, quantity=None, cash_amount=None, current_quantities=None):
        self.submitted_orders.append({
            'symbol': symbol,
            'quantity': quantity,
            'cash_amount': cash_amount,
            'current_quantities': current_quantities,
        })
        order_quantity = quantity if quantity is not None else 1
        return Order(symbol, order_quantity, 'buy', order_type, time_in_force, None)

    def get_orders(self, status, num_orders):
        return []

    def get_positions(self, symbols):
        return [position for position in self.positions if position.symbol in symbols]

    def get_all_positions(self):
        self.get_all_positions_calls += 1
        return self.positions


def test_invalid_execution_api_object():
    with pytest.raises(ValueError):
        NotAValidAPI = object
        Portfolio(NotAValidAPI)


def test_portfolio_initialization_for_all_execution_apis():
    try:
        for ExecutionAPI in AbstractExecutionAPI.__subclasses__():
            Portfolio(execution_api_class=ExecutionAPI)
    except MissingAPIKeyError:
        # We are not supplying API keys, so we expect to get a MissingAPIKeyError
        pass
    except Exception:
        pytest.fail("Exception while attempting to create a portfolio using one of the Execution API classes")


def test_rebalance_reuses_position_cache_and_skips_tiny_adjustments():
    portfolio = Portfolio(
        execution_api_class=FakeExecutionAPI,
        api_public_key='test-public-key',
        api_secret_key='test-secret-key',
    )

    orders = portfolio.rebalance({'AAPL': 0.095, 'MSFT': 0.08}, orders_per_minute=1000000)

    assert len(orders) == 1
    assert portfolio.execution_api.get_all_positions_calls == 1
    assert portfolio.execution_api.submitted_orders[0]['symbol'] == 'MSFT'
    assert portfolio.execution_api.submitted_orders[0]['cash_amount'] == -200.0
    assert portfolio.execution_api.submitted_orders[0]['current_quantities'] == {
        'AAPL': 10,
        'MSFT': 10,
    }
