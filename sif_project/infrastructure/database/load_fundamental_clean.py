"""Cleans fundamental data, calculates ratios, and stores them in fundamental_clean"""
from typing import List, Tuple
from copy import deepcopy

import pandas as pd
import numpy as np

TABLE_NAME = 'fundamental_clean'
"""The dimension we're calculating factors from.
See https://www.quandl.com/databases/SF1/documentation?anchor=dimensions"""
DIMENSION = 'ARQ'


def calculate_average_factors(data: List[pd.DataFrame], rolling_period=4):
    """
    Calculates equityavg, assetsavg, and invcapavg in-place
    Args:
        data: Each element represents a reporting period, with each period containing a DataFrame with
            fundamental data indexed by ticker
        rolling_period: The number of periods to include in the average calculation. 4 (a full fiscal year) by default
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


def calculate_factors_period(data: pd.DataFrame):
    """
    Calculates all factors for a single reporting period in-place. Please not that equityavg, assetsavg, and invcapavg
    must be calculated separately (as they rely on more than one period of data). See #calculate_averages.
    Note that this expects all data to be adjusted for USD already.
    Args:
        data: DataFrame for the day with fundamental data indexed by ticker
    """
    data.loc[:, 'ebt'] = data['taxexp'] + data['netinc']
    data.loc[:, 'ebitda'] = data['ebt'] + data['depamor']
    data.loc[:, 'ebitdausd'] = data['ebitda']
    data.loc[:, 'marketcap'] = data['price'] * data['sharefactor'] * data['sharesbas']
    data.loc[:, 'ev'] = data['marketcap'] + data['debtusd'] - data['cashnequsd']
    data.loc[:, 'invcap'] = data['debt'] + data['assets'] - data['intangibles'] - \
                            data['cashneq'] - data['liabilitiesc']
    data.loc[:, 'tangibles'] = data['assets'] - data['intangibles']
    data.loc[:, 'roe'] = data['netinccmn'] / data['equityavg']
    data.loc[:, 'roa'] = data['netinccmn'] / data['assetsavg']
    data.loc[:, 'fcf'] = data['ncfo'] - data['capex']
    data.loc[:, 'roic'] = data['ebit'] / data['invcapavg']
    data.loc[:, 'grossmargin'] = data['gp'] / data['revenue']
    data.loc[:, 'netmargin'] = data['netinccmn'] / data['revenue']
    data.loc[:, 'ebitdamargin'] = data['ebitda'] / data['revenue']
    data.loc[:, 'ros'] = data['ebit'] / data['revenue']
    data.loc[:, 'assetturnover'] = data['revenue'] / data['assetsavg']
    data.loc[:, 'payoutratio'] = data['dps'] / data['epsusd']
    data.loc[:, 'evebitda'] = data['ev'] / data['ebitdausd']
    data.loc[:, 'evebit'] = data['ev'] / data['ebitusd']
    data.loc[:, 'pe'] = data['marketcap'] / data['netinccmnusd']
    data.loc[:, 'pe1'] = data['price'] / data['epsusd']
    data.loc[:, 'sps'] = data['sharefactor'] * data['revenueusd'] / data['shareswa']
    data.loc[:, 'ps1'] = data['price'] / data['sps']
    data.loc[:, 'ps'] = data['marketcap'] / data['revenueusd']
    data.loc[:, 'pb'] = data['marketcap'] / data['equityusd']
    data.loc[:, 'de'] = data['liabilities'] / data['equity']
    data.loc[:, 'divyield'] = data['dps'] / data['price']
    data.loc[:, 'currentratio'] = data['assetsc'] / data['liabilitiesc']
    data.loc[:, 'workingcapital'] = data['assetsc'] - data['liabilitiesc']
    data.loc[:, 'fcfps'] = data['fcf'] / (data['shareswa'] * data['sharefactor'])
    data.loc[:, 'bvps'] = data['sharefactor'] * data['equity'] / data['shareswa']
    data.loc[:, 'tbvps'] = data['sharefactor'] * data['tangibles'] / data['shareswa']


def convert_to_usd(df: pd.DataFrame):
    """
    Converts factors in df to usd by dividing by fxusd
    Args:
        df: Dataframe indexed by ticker with statement information
    """
    for c in df.select_dtypes('number').columns:
        # Only adjust values that are not already in usd
        if 'usd' not in c:
            df.loc[:, c] = df[c] / df['fxusd']


def calculate_all_factors(data: List[pd.DataFrame]):
    """
    Calculates all factors from the given data.
    Args:
        data: List of dataframes, each corresponding to a single period (fiscal quarter).
        dataframe should be indexed by ticker
    """
    calculate_average_factors(data)
    for quarter in data:
        convert_to_usd(quarter)
        calculate_factors_period(quarter)


def convert_database_to_df(cols: List[str], response: List[Tuple]) -> List[pd.DataFrame]:
    """
    Converts data taken from the database to a DataFrame
    Args:
        cols: List of column names
        response: List of tuples, with each corresponding to a table row sorted by reportperiod descending.

    Returns:
        List of dataframes, with each corresponding to a single fiscal quarter.
        Each dataframe is indexed by ticker.
    """
    df_format = {}
    for i in cols:
        df_format[i] = []

    rp_index = cols.index('reportperiod')
    ticker_index = cols.index('ticker')
    # Go through and group the data by quarter
    data = []
    curr_report_period = response[0][rp_index]
    period_data = deepcopy(df_format)
    included_tickers = []
    for d in response:
        if d[rp_index] != curr_report_period:
            # We're moving on to a new fiscal quarter
            data.append(pd.DataFrame(period_data).set_index(['ticker']))
            period_data = deepcopy(df_format)
            curr_report_period = d[rp_index]
            included_tickers = []
        # Make sure this isn't a duplicate entry
        if d[ticker_index] not in included_tickers:
            included_tickers.append(d[ticker_index])
            for i in range(0, len(cols)):
                period_data[cols[i]].append(d[i])
    data.append(pd.DataFrame(period_data).set_index(['ticker']))
    return data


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

    data = convert_database_to_df(cols, response)
    calculate_all_factors(data)
    print(data)
