import pytest

from sif.siflive.execution_apis.abstract_execution_api import \
    AbstractExecutionAPI
from sif.siflive.portfolio import Portfolio
from sif.siflive.portfolio import MissingAPIKeyError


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
