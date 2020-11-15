"""Cleans fundamental data, calculates ratios, and stores them in fundamental_clean"""
from typing import List
from copy import deepcopy

import sif_utils as su
import pandas as pd
import numpy as np

TABLE_NAME = 'fundamental_clean'
"""The dimension we're calculating factors from.
See https://www.quandl.com/databases/SF1/documentation?anchor=dimensions"""
DIMENSION = 'ARQ'


def calculate_average_factors(data: List[pd.DataFrame], rolling_period=4) -> List[pd.DataFrame]:
    """
    Calculates equityavg, assetsavg, and invcapavg in-place, returning the same structure
    Args:
        data: Each element represents a reporting period, with each period containing a DataFrame with
            fundamental data indexed by ticker
        rolling_period: The number of periods to include in the average calculation. 4 (a full fiscal year) by default

    Returns: List of periods containing calculated averages
    """
    for i in range(0, len(data)):
        if i < rolling_period:
            data_subset = data[0:i + 1]
        else:
            data_subset = data[i - 3:i + 1]
        data[i].loc[:, 'equityavg'] = pd.Series(np.full(len(data[i].index), 0), data[i].index)
        data[i].loc[:, 'assetsavg'] = pd.Series(np.full(len(data[i].index), 0), data[i].index)
        data[i].loc[:, 'invcapavg'] = pd.Series(np.full(len(data[i].index), 0), data[i].index)
        for quarter in data_subset:
            data[i].loc[:, 'equityavg'] += quarter['equity'] / len(data_subset)
            data[i].loc[:, 'assetsavg'] += quarter['assets'] / len(data_subset)
            data[i].loc[:, 'invcapavg'] += quarter['invcap'] / len(data_subset)
    return data

def calculate_factors_period(data: pd.DataFrame) -> pd.DataFrame:
    """
    Calculates all factors for a single reporting period. Please not that equityavg, assetsavg, and invcapavg
    must be calculated separately (as they rely on more than one period of data). See #calculate_averages
    Args:
        data: DataFrame for the day with fundamental data indexed by ticker

    Returns: DataFrame containing factors indexed by ticker
    """
    factors = pd.DataFrame()

    factors.loc[:, 'ebt'] = data['taxexp'] + data['netinc']
    factors.loc[:, 'ebitda'] = factors['ebt'] + data['depamor']
    factors.loc[:, 'fxusd'] = data['fxusd']
    factors.loc[:, 'ebitdausd'] = factors['ebitda'] / factors['fxusd']
    factors.loc[:, 'marketcap'] = data['price'] * data['sharefactor'] * data['sharebas']
    factors.loc[:, 'ev'] = factors['marketcap'] + data['debtusd'] - data['cashnequsd']
    factors.loc[:, 'invcap'] = data['debt'] + data['assets'] - data['intangibles'] - \
                               data['cashneq'] - data['liabilitiesc']
    factors.loc[:, 'tangibles'] = data['assets'] - data['intangibles']
    factors.loc[:, 'roe'] = data['netinccmn'] / data['equityavg']
    factors.loc[:, 'roa'] = data['netinccmn'] / data['assetsavg']
    factors.loc[:, 'fcf'] = data['ncfo'] - data['capex']
    factors.loc[:, 'roic'] = data['ebit'] / data['invcapavg']
    factors.loc[:, 'grossmargin'] = data['gp'] / data['revenue']
    factors.loc[:, 'netmargin'] = data['netinccmn'] / data['revenue']
    factors.loc[:, 'ebitdamargin'] = factors['ebitda'] / data['revenue']
    factors.loc[:, 'ros'] = data['ebit'] / data['revenue']
    factors.loc[:, 'assetturnover'] = data['revenue'] / factors['assetsavg']
    factors.loc[:, 'payoutratio'] = data['dps'] / data['epsusd']
    factors.loc[:, 'evebitda'] = factors['ev'] / factors['ebitdausd']
    factors.loc[:, 'evebit'] = factors['ev'] / data['ebitusd']
    factors.loc[:, 'pe'] = factors['marketcap'] / data['netinccmnusd']
    factors.loc[:, 'pe1'] = data['price'] / data['epsusd']
    factors.loc[:, 'sps'] = data['sharefactor'] * data['revenueusd'] / data['shareswa']
    factors.loc[:, 'ps1'] = data['price'] / data['sps']
    factors.loc[:, 'ps'] = factors['marketcap'] / data['revenueusd']
    factors.loc[:, 'pb'] = factors['marketcap'] / data['equityusd']
    factors.loc[:, 'de'] = data['liabilities'] / data['equity']
    factors.loc[:, 'divyield'] = data['dps'] / data['price']
    factors.loc[:, 'currentratio'] = data['assetsc'] / data['liabilitiesc']
    factors.loc[:, 'workingcapital'] = data['assetsc'] - data['liabilitiesc']
    factors.loc[:, 'fcfps'] = data['fcf'] / (data['shareswa'] * data['sharefactor'])
    factors.loc[:, 'bvps'] = data['sharefactor'] * data['equity'] / data['shareswa']
    factors.loc[:, 'tbvps'] = data['sharefactor'] * data['tangibles'] / data['shareswa']

    return factors

def calculate_all_factors(data: List[pd.DataFrame]) -> List[pd.DataFrame]:
    """
    Calculates all factors from the given data.
    Args:
        data: List of dataframes, each corresponding to a single period (fiscal quarter).
        dataframe should be indexed by ticker

    Returns: factors corresponding to the given data
    """
    averages = calculate_average_factors(data)
    # data_with_averages = [averages[i].merge(data[i]) for i in range(0, len(data))]
    return averages

def testing():
    query = "SELECT * FROM fundamental_raw" \
            f" WHERE dimension='{DIMENSION}'" \
            f" AND (ticker='MSFT' OR ticker='GE')" \
            f"ORDER BY reportperiod ASC"
    # cols, response = su.execute_query(query)
    # np.save(file='cols', arr=cols)
    # np.save(file='response', arr=response)
    cols = list(np.load('cols.npy'))
    response = list(np.load('response.npy', allow_pickle=True))

    df_format = {}
    for i in cols:
        df_format[i] = []

    rp_index = cols.index('reportperiod')
    ticker_index = cols.index('ticker')
    # Go through and group the data by quarter
    data = []
    curr_reportperiod = response[0][rp_index]
    period_data = deepcopy(df_format)
    included_tickers = []
    for d in response:
        if d[rp_index] != curr_reportperiod:
            # We're moving on to a new fiscal quarter
            data.append(pd.DataFrame(period_data).set_index(['ticker']))
            period_data = deepcopy(df_format)
            curr_reportperiod = d[rp_index]
            included_tickers = []
        # Make sure this isn't a duplicate entry
        if d[ticker_index] not in included_tickers:
            included_tickers.append(d[ticker_index])
            for i in range(0, len(cols)):
                period_data[cols[i]].append(d[i])
    calculate_all_factors(data)

testing()
