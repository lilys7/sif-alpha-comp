import pytest
import pandas as pd
import sif_project.infrastructure.database.load_fundamental_clean as lf
from datetime import date


@pytest.fixture(name="test_columns")
def create_test_columns():
    return ['ticker', 'dimension', 'calendardate', 'datekey', 'reportperiod', 'lastupdated', 'accoci', 'assets',
            'assetsc', 'assetsnc', 'capex', 'cashneq', 'cashnequsd', 'cor', 'consolinc', 'debt',
            'debtc', 'debtnc', 'debtusd', 'deferredrev', 'depamor', 'deposits', 'dps', 'ebit',
            'ebitusd', 'eps', 'epsdil', 'epsusd', 'equity', 'equityusd', 'fxusd', 'gp', 'intangibles',
            'intexp', 'inventory', 'investments', 'investmentsc', 'investmentsnc', 'liabilities', 'liabilitiesc',
            'liabilitiesnc', 'ncf', 'ncfbus', 'ncfcommon', 'ncfdebt', 'ncfdiv', 'ncff', 'ncfi', 'ncfinv', 'ncfo',
            'ncfx', 'netinc', 'netinccmn', 'netinccmnusd', 'netincdis', 'netincnci', 'opex', 'opinc', 'payables',
            'ppnenet', 'prefdivis', 'price', 'receivables', 'retearn', 'revenue', 'revenueusd', 'rnd', 'sbcomp',
            'sgna', 'sharefactor', 'sharesbas', 'shareswa', 'shareswadil', 'taxassets', 'taxexp', 'taxliabilities']


@pytest.fixture(name="test_multiple_companies")
def create_test_multiple_companies():
    d1 = date(2020, 3, 31)
    d2 = date(2020, 6, 30)
    d3 = date(2020, 9, 30)
    d4 = date(2020, 12, 31)
    d5 = date(2021, 3, 31)
    return [
        ('LUV', 'ARQ', d1, d1, d1, d1, 1, 10, 0, 0, 3, 2, 1, 3, 1, 15, 1, 15, 15, 3, 2, 2, 1, 2, 2, 1, .5, 1, 25, 25, 1,
         34, 75, 0, 5, 5, 5, 5, 25, 25, 25, 3, 3, 3, 3, 3, 3, 2, 2, 1, 1, 2, 1, 1,
         2, 3, 3, 1, 2, 3, 4, 5, 12, 2, 50, 50, 3, 2, 1, 8, 1, 1, 1, 0, 2, 2),
        ('AA', 'ARQ', d1, d1, d1, d1, 2, 12, 1, 1, 4, 1, 2, 3, 1, 20, 3, 12, 15, 3, 2, 2, 1, 2, 2, 1, 1, 1, 33, 17, 1,
         34, 75, 0, 5, 5, 5, 5, 25, 25, 25, 3, 3, 3, 3, 3, 3, 2, 2, 1, 1, 2, 1, 1,
         2, 3, 3, 1, 5, 3, 4, 5, 12, 5, 50, 50, 3, 2, 1, 8, 1, 1, 1, 0, 2, 2)
    ]


def test_single_day():
    data = pd.DataFrame({'ticker': ['MSFT', 'AAPL'],
                         'taxexp': [1, 2], 'netinc': [1, 1], 'depamor': [3, 3]}).set_index(['ticker'])

    result = lf.calculate_factors(data)

    print(result)
