from datetime import date

import pytest

from sif.sifinfra.database.load_fundamental_clean import (
    calculate_all_factors, convert_database_to_df, convert_to_usd)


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
         2, 3, 3, 1, 5, 3, 4, 5, 12, 5, 50, 50, 3, 2, 1, 8, 1, 1, 1, 0, 2, 2),
        ('LUV', 'ARQ', d2, d2, d2, d2, 1, 10, 0, 0, 3, 2, 1, 3, 1, 15, 1, 15, 15, 3, 2, 2, 1, 2, 2, 1, .5, 1, 25, 25, 1,
         34, 75, 0, 5, 5, 5, 5, 25, 25, 25, 3, 3, 3, 3, 3, 3, 2, 2, 1, 1, 2, 1, 1,
         2, 3, 3, 1, 2, 3, 4, 5, 12, 2, 50, 50, 3, 2, 1, 8, 1, 1, 1, 0, 2, 2),
        ('AA', 'ARQ', d2, d2, d2, d2, 2, 12, 1, 1, 4, 1, 2, 3, 1, 20, 3, 12, 15, 3, 2, 2, 1, 2, 2, 1, 1, 1, 33, 17, 1,
         34, 75, 0, 5, 5, 5, 5, 25, 25, 25, 3, 3, 3, 3, 3, 3, 2, 2, 1, 1, 2, 1, 1,
         2, 3, 3, 1, 5, 3, 4, 5, 12, 5, 50, 50, 3, 2, 1, 8, 1, 1, 1, 0, 2, 2),
        ('LUV', 'ARQ', d3, d3, d3, d3, 1, 10, 0, 0, 3, 2, 1, 3, 1, 15, 1, 15, 15, 3, 2, 2, 1, 2, 2, 1, .5, 1, 25, 25, 1,
         34, 75, 0, 5, 5, 5, 5, 25, 25, 25, 3, 3, 3, 3, 3, 3, 2, 2, 1, 1, 2, 1, 1,
         2, 3, 3, 1, 2, 3, 4, 5, 12, 2, 50, 50, 3, 2, 1, 8, 1, 1, 1, 0, 2, 2),
        ('AA', 'ARQ', d3, d3, d3, d3, 2, 12, 1, 1, 4, 1, 2, 3, 1, 20, 3, 12, 15, 3, 2, 2, 1, 2, 2, 1, 1, 1, 33, 17, 1,
         34, 75, 0, 5, 5, 5, 5, 25, 25, 25, 3, 3, 3, 3, 3, 3, 2, 2, 1, 1, 2, 1, 1,
         2, 3, 3, 1, 5, 3, 4, 5, 12, 5, 50, 50, 3, 2, 1, 8, 1, 1, 1, 0, 2, 2),
        ('LUV', 'ARQ', d4, d4, d4, d4, 1, 10, 0, 0, 3, 2, 1, 3, 1, 15, 1, 15, 15, 3, 2, 2, 1, 2, 2, 1, .5, 1, 25, 25, 1,
         34, 75, 0, 5, 5, 5, 5, 25, 25, 25, 3, 3, 3, 3, 3, 3, 2, 2, 1, 1, 2, 1, 1,
         2, 3, 3, 1, 2, 3, 4, 5, 12, 2, 50, 50, 3, 2, 1, 8, 1, 1, 1, 0, 2, 2),
        ('AA', 'ARQ', d4, d4, d4, d4, 2, 12, 1, 1, 4, 1, 2, 3, 1, 20, 3, 12, 15, 3, 2, 2, 1, 2, 2, 1, 1, 1, 33, 17, 1,
         34, 75, 0, 5, 5, 5, 5, 25, 25, 25, 3, 3, 3, 3, 3, 3, 2, 2, 1, 1, 2, 1, 1,
         2, 3, 3, 1, 5, 3, 4, 5, 12, 5, 50, 50, 3, 2, 1, 8, 1, 1, 1, 0, 2, 2),
        ('LUV', 'ARQ', d5, d5, d5, d5, 1, 10, 0, 0, 3, 2, 1, 3, 1, 15, 1, 15, 15, 3, 2, 2, 1, 2, 2, 1, .5, 1, 25, 25, 1,
         34, 75, 0, 5, 5, 5, 5, 25, 25, 25, 3, 3, 3, 3, 3, 3, 2, 2, 1, 1, 2, 1, 1,
         2, 3, 3, 1, 2, 3, 4, 5, 12, 2, 50, 50, 3, 2, 1, 8, 1, 1, 1, 0, 2, 2),
        ('AA', 'ARQ', d5, d5, d5, d5, 2, 12, 1, 1, 4, 1, 2, 3, 1, 20, 3, 12, 15, 3, 2, 2, 1, 2, 2, 1, 1, 1, 33, 17, 1,
         34, 75, 0, 5, 5, 5, 5, 25, 25, 25, 3, 3, 3, 3, 3, 3, 2, 2, 1, 1, 2, 1, 1,
         2, 3, 3, 1, 5, 3, 4, 5, 12, 5, 50, 50, 3, 2, 1, 8, 1, 1, 1, 0, 2, 2),
    ]


@pytest.fixture(name="test_forex")
def create_test_forex():
    d1 = date(2020, 3, 31)
    d2 = date(2020, 6, 30)
    return (1.2, 1.5, [  # Forex 1, Forex 2, factors
        ('LUV', 'ARQ', d1, d1, d1, d1, 1, 10, 0, 0, 3, 2, 1, 3, 1, 15, 1, 15, 15, 3, 2, 2, 1, 2, 2, 1, .5, 1, 25, 25,
         1.2, 34, 75, 0, 5, 5, 5, 5, 25, 25, 25, 3, 3, 3, 3, 3, 3, 2, 2, 1, 1, 2, 1, 1,
         2, 3, 3, 1, 2, 3, 4, 5, 12, 2, 50, 50, 3, 2, 1, 8, 1, 1, 1, 0, 2, 2),
        ('LUV', 'ARQ', d2, d2, d2, d2, 1, 10, 0, 0, 3, 2, 1, 3, 1, 15, 1, 15, 15, 3, 2, 2, 1, 2, 2, 1, .5, 1, 25, 25,
         1.5, 34, 75, 0, 5, 5, 5, 5, 25, 25, 25, 3, 3, 3, 3, 3, 3, 2, 2, 1, 1, 2, 1, 1,
         2, 3, 3, 1, 2, 3, 4, 5, 12, 2, 50, 50, 3, 2, 1, 8, 1, 1, 1, 0, 2, 2),
    ])


@pytest.fixture(name="usd_cols")
def create_usd_cols():
    return {'ebitdausd', 'ev', 'debtusd', 'cashnequsd', 'dps', 'marketcap', 'sps', 'equityusd', 'ebitusd',
            'price', 'epsusd', 'netinccmnusd', 'revenueusd'}


def test_convert_database_to_df(test_columns, test_multiple_companies):
    data = convert_database_to_df(test_columns, test_multiple_companies)

    assert len(data) == 5
    for i in range(0, len(data)):
        quarter = data[i]
        assert quarter['reportperiod'][0] == quarter['reportperiod'][1]
        # Exclude ticker
        for j in range(1, len(test_columns)):
            actual = quarter[test_columns[j]]

            assert actual['LUV'] == test_multiple_companies[i * 2][j]
            assert actual['AA'] == test_multiple_companies[i * 2 + 1][j]


def test_convert_to_usd(test_columns, test_forex, usd_cols):
    data = convert_database_to_df(test_columns, test_forex[2])
    for i in range(0, 2):
        quarter = data[i]
        convert_to_usd(quarter)
        exchange_rate = test_forex[i]

        for c in quarter.select_dtypes('number').columns:
            adj = quarter[c][0]
            original = test_forex[2][i][test_columns.index(c)]
            if c in usd_cols:
                assert adj == original
            else:
                assert adj == (original / exchange_rate)


def test_calculate_average_factors(test_columns, test_multiple_companies):
    data = convert_database_to_df(test_columns, test_multiple_companies)
    calculate_all_factors(data, rolling_period=4)

    for factor in ['equity', 'assets', 'invcap']:
        assert data[0][f'{factor}avg'].equals(data[0][factor])
        assert data[1][f'{factor}avg'].equals((data[0][factor] + data[1][factor]) / 2)
        assert data[2][f'{factor}avg'].equals((data[0][factor] + data[1][factor] + data[2][factor]) / 3)
        assert data[3][f'{factor}avg'].equals(
            (data[0][factor] + data[1][factor] + data[2][factor] + data[3][factor]) / 4)
        assert data[4][f'{factor}avg'].equals(
            (data[1][factor] + data[2][factor] + data[3][factor] + data[4][factor]) / 4)


def test_calculate_all_factors(test_columns, test_multiple_companies):
    data = convert_database_to_df(test_columns, test_multiple_companies)
    calculate_all_factors(data)

    for quarter in data:
        # Just sanity check a couple to make sure everything's adding correctly
        assert quarter['ebt'].equals(quarter['taxexp'] + quarter['netinc'])
        assert quarter['marketcap'].equals(quarter['price'] * quarter['sharefactor'] * quarter['sharesbas'])
        assert quarter['roe'].equals(quarter['netinccmn'] / quarter['equityavg'])
