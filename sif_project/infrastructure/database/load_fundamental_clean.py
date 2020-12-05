"""Cleans fundamental data, calculates ratios, and stores them in fundamental_clean"""
from typing import List, Tuple
from copy import deepcopy

import pandas as pd
import numpy as np
import sif_project.siftools.sif_utils as su

TABLE_NAME = 'fundamental_clean'
"""The dimension we're calculating factors from.
See https://www.quandl.com/databases/SF1/documentation?anchor=dimensions"""
DIMENSION = 'ARQ'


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


def calculate_all_factors(data: List[pd.DataFrame], rolling_period=4):
    """
    Calculates all factors from the given data.
    Args:
        data: List of dataframes, each corresponding to a single period (fiscal quarter).
              dataframe should be indexed by ticker
        rolling_period: Number of quarters to calculate average factors with. Default is 4 (full year)
    """
    for i in range(0, len(data)):
        quarter = data[i]
        convert_to_usd(quarter)
        quarter.loc[:, 'invcap'] = quarter['debt'] + quarter['assets'] - quarter['intangibles'] - \
                                   quarter['cashneq'] - quarter['liabilitiesc']
        # Calculate average factors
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

        # Calculate rest of factors
        quarter.loc[:, 'ebt'] = quarter['taxexp'] + quarter['netinc']
        quarter.loc[:, 'ebitda'] = quarter['ebt'] + quarter['depamor']
        quarter.loc[:, 'ebitdausd'] = quarter['ebitda']
        quarter.loc[:, 'marketcap'] = quarter['price'] * quarter['sharefactor'] * quarter['sharesbas']
        quarter.loc[:, 'ev'] = quarter['marketcap'] + quarter['debtusd'] - quarter['cashnequsd']
        quarter.loc[:, 'tangibles'] = quarter['assets'] - quarter['intangibles']
        quarter.loc[:, 'roe'] = quarter['netinccmn'] / quarter['equityavg']
        quarter.loc[:, 'roa'] = quarter['netinccmn'] / quarter['assetsavg']
        quarter.loc[:, 'fcf'] = quarter['ncfo'] - quarter['capex']
        quarter.loc[:, 'roic'] = quarter['ebit'] / quarter['invcapavg']
        quarter.loc[:, 'grossmargin'] = quarter['gp'] / quarter['revenue']
        quarter.loc[:, 'netmargin'] = quarter['netinccmn'] / quarter['revenue']
        quarter.loc[:, 'ebitdamargin'] = quarter['ebitda'] / quarter['revenue']
        quarter.loc[:, 'ros'] = quarter['ebit'] / quarter['revenue']
        quarter.loc[:, 'assetturnover'] = quarter['revenue'] / quarter['assetsavg']
        quarter.loc[:, 'payoutratio'] = quarter['dps'] / quarter['epsusd']
        quarter.loc[:, 'evebitda'] = quarter['ev'] / quarter['ebitdausd']
        quarter.loc[:, 'evebit'] = quarter['ev'] / quarter['ebitusd']
        quarter.loc[:, 'pe'] = quarter['marketcap'] / quarter['netinccmnusd']
        quarter.loc[:, 'pe1'] = quarter['price'] / quarter['epsusd']
        quarter.loc[:, 'sps'] = quarter['sharefactor'] * quarter['revenueusd'] / quarter['shareswa']
        quarter.loc[:, 'ps1'] = quarter['price'] / quarter['sps']
        quarter.loc[:, 'ps'] = quarter['marketcap'] / quarter['revenueusd']
        quarter.loc[:, 'pb'] = quarter['marketcap'] / quarter['equityusd']
        quarter.loc[:, 'de'] = quarter['liabilities'] / quarter['equity']
        quarter.loc[:, 'divyield'] = quarter['dps'] / quarter['price']
        quarter.loc[:, 'currentratio'] = quarter['assetsc'] / quarter['liabilitiesc']
        quarter.loc[:, 'workingcapital'] = quarter['assetsc'] - quarter['liabilitiesc']
        quarter.loc[:, 'fcfps'] = quarter['fcf'] / (quarter['shareswa'] * quarter['sharefactor'])
        quarter.loc[:, 'bvps'] = quarter['sharefactor'] * quarter['equity'] / quarter['shareswa']
        quarter.loc[:, 'tbvps'] = quarter['sharefactor'] * quarter['tangibles'] / quarter['shareswa']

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

    cal_index = cols.index('calendardate')
    ticker_index = cols.index('ticker')
    # Go through and group the data by quarter
    data = []
    curr_report_period = response[0][cal_index]
    period_data = deepcopy(df_format)
    included_tickers = []
    for d in response:
        if d[cal_index] != curr_report_period:
            # We're moving on to a new fiscal quarter
            data.append(pd.DataFrame(period_data).set_index(['ticker']))
            period_data = deepcopy(df_format)
            curr_report_period = d[cal_index]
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
            f"ORDER BY calendardate ASC"
    # cols, response = su.execute_query(query)
    # np.save(file='cols', arr=cols)
    # np.save(file='response', arr=response)
    # cols = list(np.load('cols.npy'))
    # response = list(np.load('response.npy', allow_pickle=True))

    # data = convert_database_to_df(cols, response)
    # np.save(file='database_df', arr=data)
    data = list(np.load('database_df.npy', allow_pickle=True))
    calculate_all_factors(data)
    print('processed...')


testing()

