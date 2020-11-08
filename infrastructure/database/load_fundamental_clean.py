"""Cleans fundamental data, calculates ratios, and stores them in fundamental_clean"""
import sif_utils as su
import pandas as pd
import numpy as np

TABLE_NAME = 'fundamental_clean'
"""The dimension we're calculating factors from.
See https://www.quandl.com/databases/SF1/documentation?anchor=dimensions"""
DIMENSION = 'ARQ'


def calculate_factors(data: pd.DataFrame) -> pd.DataFrame:
    """
    Calculates all factors from the given data
    Args:
        data: DataFrame for the day with fundamental data indexed by ticker

    Returns: DataFrame containing factors indexed by ticker
    """
    factors = pd.DataFrame()

    factors.loc[:, 'ebt'] = data['taxexp'] + data['netinc']
    factors.loc[:, 'ebitda'] = factors['ebt'] + data['depamor']
    # TODO: Foreign exchange
    factors.loc[:, 'marketcap'] = data['price'] * data['sharefactor'] * data['sharebas']
    factors.loc[:, 'ev'] = factors['marketcap'] + data['debtusd'] - data['cashnequsd']
    factors.loc[:, 'invcap'] = data['debt'] + data['assets'] - data['intangibles'] - \
                               data['cashneq'] - data['liabilitiesc']
    factors.loc[:, 'equityavg'] # TODO
    factors.loc[:, 'assetsavg'] # TODO
    factors.loc[:, 'invcapavg'] #TODO
    factors.loc[:, 'tangibles'] = data['assets'] - data['intangibles']
    factors.loc[:, 'roe'] = data['netinccmn'] / factors['equityavg']
    factors.loc[:, 'roa'] = data['netinccmn'] / factors['assetsavg']
    factors.loc[:, 'fcf'] = data['ncfo'] - data['capex']
    factors.loc[:, 'roic'] = data['ebit'] / factors['invcapavg']
    factors.loc[:, 'grossmargin'] = data['gp'] / data['revenue']
    factors.loc[:, 'netmargin'] = data['netinccmn'] / data['revenue']
    factors.loc[:, 'ebitdamargin'] = factors['ebitda'] / data['revenue']
    factors.loc[:, 'ros'] = data['ebit'] / data['revenue']
    factors.loc[:, 'assetturnover'] = data['revenue'] / factors['assetsavg']
    factors.loc[:, 'payoutratio'] = data['dps'] / data['epsusd']
    # factors.loc[:, 'evebitda'] = factors['ev'] / factors[] TODO: Forex
    factors.loc[:, 'evebit'] = factors['ev'] / data['ebitusd']
    factors.loc[:, 'pe'] = factors['marketcap'] / data['netinccmnusd']
    factors.loc[:, 'pe1'] = data['price'] / data['epsusd']
    factors.loc[:, 'sps']
    factors.loc[:, 'ps1']
    factors.loc[:, 'ps']
    factors.loc[:, 'pb']
    factors.loc[:, 'de']
    factors.loc[:, 'divyield']
    factors.loc[:, 'currentratio']
    factors.loc[:, 'workingcapital']
    factors.loc[:, 'fcfps']
    factors.loc[:, 'bvps']
    factors.loc[:, 'tbvps']
    return factors

def testing():
    query = "SELECT * FROM fundamental_raw" \
            f" WHERE dimension='{DIMENSION}'" \
            f" AND ticker='MSFT'"
    cols, response = su.execute_query(query)

    print(cols)
    print(response)
