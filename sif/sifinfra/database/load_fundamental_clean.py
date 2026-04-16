"""Cleans fundamental data, calculates ratios, and stores them in fundamental_clean"""
from copy import deepcopy
from datetime import date
from typing import List, Tuple

import pandas as pd
import psycopg2

import sif.sifinfra.sif_utils as su
from sif.configs.db_config import CONNECTION_PARAMS, table_info

TABLE_NAME = 'fundamental_clean'
"""Columns that are already in USD, and hence don't need to be converted. Directly from Shradar API."""
USD_COLS = {'ebitdausd', 'ev', 'debtusd', 'cashnequsd', 'dps', 'marketcap', 'sps', 'equityusd', 'ebitusd',
            'price', 'epsusd', 'netinccmnusd', 'revenueusd'}


def create_upsert_template(table_name: str, columns: List[str], prime_key: List[str]):
    """Creates template for inserting new data into table

    Args:
        table_name: String identifying which table to use in template
        columns: List of strings, all columns names
        prime_key: List of strings, each item is a prime key

    Returns:
        String - upsert template
    """
    part1 = "INSERT INTO %s" % table_name
    part2 = "(" + ",".join(columns) + ")"
    part3 = "VALUES"
    part4 = "(" + ",".join(["%s" for i in range(len(columns))]) + ")"
    part5 = "ON CONFLICT (%s) DO UPDATE SET" % ",".join(prime_key)
    part6 = ','.join(f"{col}=EXCLUDED.{col}" for col in columns if col not in prime_key)
    return " ".join([part1, part2, part3, part4, part5, part6]) + ";"


def convert_to_usd(df: pd.DataFrame):
    """
    Converts factors in df to usd by dividing by fxusd.
    Args:
        df: Dataframe with statement information.
    """
    fx = df['fxusd'].copy(deep=True)
    for c in df.select_dtypes('number').columns:
        # Only adjust values that are not already in usd
        if c not in USD_COLS:
            df.loc[:, c] = df[c] / fx


def calculate_all_factors(data: List[pd.DataFrame], rolling_period=4):
    """
    Calculates all factors from the given data.
    Args:
        data: List of dataframes, each corresponding to a single period (fiscal quarter) and indexed by ticker.
        rolling_period: Number of quarters to calculate average factors with. Default is 4 (full year).
    """
    for i in range(0, len(data)):
        quarter = data[i]
        convert_to_usd(quarter)
        quarter.loc[:, 'invcap'] = quarter['debt'] + quarter['assets'] - quarter['intangibles'] \
            - quarter['cashneq'] - quarter['liabilitiesc']
        # Calculate average factors
        if i < rolling_period:
            data_subset = data[0:i]
        else:
            data_subset = data[i - 3:i]
        quarter.loc[:, 'equityavg'] = quarter['equity'].copy()
        quarter.loc[:, 'assetsavg'] = quarter['assets'].copy()
        quarter.loc[:, 'invcapavg'] = quarter['invcap'].copy()
        # Get the number of times the tickers are present in the given subset so we average correctly.
        # To start everything in this quarter appears once.
        ticker_frequency = pd.Series(index=quarter.index, dtype=int) + 1
        for q in data_subset:
            quarter.loc[:, 'equityavg'] = quarter['equityavg'].add(q['equity'], fill_value=0)
            quarter.loc[:, 'assetsavg'] = quarter['assetsavg'].add(q['assets'], fill_value=0)
            quarter.loc[:, 'invcapavg'] = quarter['invcapavg'].add(q['invcap'], fill_value=0)
            for ticker in ticker_frequency.index:
                if ticker in q.index:
                    ticker_frequency[ticker] += 1
        quarter.loc[:, 'equityavg'] = quarter.loc[:, 'equityavg'] / ticker_frequency
        quarter.loc[:, 'assetsavg'] = quarter.loc[:, 'assetsavg'] / ticker_frequency
        quarter.loc[:, 'invcapavg'] = quarter.loc[:, 'invcapavg'] / ticker_frequency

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
    Converts data taken from the database to a DataFrame.
    Args:
        cols: List of column names
        response: List of tuples, with each corresponding to a table row sorted by reportperiod descending.

    Returns:
        List of dataframes, with each corresponding to a single fiscal quarter and indexed by ticker.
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
            data.append(pd.DataFrame(period_data).set_index('ticker'))
            period_data = deepcopy(df_format)
            curr_report_period = d[cal_index]
            included_tickers = []
        # Make sure this isn't a duplicate entry
        if d[ticker_index] not in included_tickers:
            included_tickers.append(d[ticker_index])
            for i in range(0, len(cols)):
                period_data[cols[i]].append(d[i])
    data.append(pd.DataFrame(period_data).set_index('ticker'))
    return data


def update_fundamental_clean_day(last_update: date):
    """
    Updates fundamental_clean database with data from the new tickers added today.
    """
    ticker_query = "SELECT DISTINCT ticker FROM fundamental_raw" \
                   " WHERE dimension='ARQ' AND" \
                   f" lastupdated > '{last_update.strftime('%m/%d/%Y')}'"
    ticker_result = su.execute_query(ticker_query)
    if ticker_result is None:
        return
    cols, response = ticker_result
    tickers = [a[0] for a in response]

    # Find the past four reporting periods
    date_query = "SELECT DISTINCT calendardate FROM fundamental_raw" \
                 " ORDER BY calendardate DESC LIMIT 4 "
    cols, response = su.execute_query(date_query)
    four_periods_ago = response[-1][0]
    # Load data for the past four periods to compute average factors.
    tickers_or = "ticker='" + "' OR ticker='".join(tickers) + "'"
    data_query = "SELECT * FROM fundamental_raw" \
                 " WHERE dimension='ARQ' AND" \
                 f" calendardate > '{four_periods_ago.strftime('%m/%d/%Y')}'" \
                 f"AND ({tickers_or})" \
                 f" ORDER BY calendardate ASC"
    cols, response = su.execute_query(data_query)

    data = convert_database_to_df(cols, response)
    calculate_all_factors(data)
    # Only send the most recent quarter (we only got the past quarters to calculate averages).
    add_to_database([data[-1]])


def add_to_database(data: List[pd.DataFrame]):
    """
    Adds the given data to the fundamental_clean database.
    Args:
        data: List of DataFrames, each df representing a quarter and is indexed by ticker.
    """
    primary_keys = table_info[TABLE_NAME]["prime_keys"]
    with psycopg2.connect(**CONNECTION_PARAMS) as cnx:
        cursor = cnx.cursor()
        print(f"Updating {len(data)} quarters.")
        num_rows = 0
        j = 0
        for quarter in data:
            columns = ['ticker'] + list(quarter.columns)
            sql = create_upsert_template(TABLE_NAME, columns, primary_keys)

            values = [list(x) for x in quarter.to_numpy()]
            # Re-add the ticker to the values
            for i in range(0, len(values)):
                val = [quarter.index[i]] + values[i]
                values[i] = tuple(val)

            num_rows += len(values)
            for t in values:
                cursor.execute(sql, t)
            cnx.commit()
            print(f"Updated quarter {j} of {len(data)}")
            j += 1
        print(f"Updated {num_rows} rows across {len(data)} quarters.")


def process_all_data():
    """
    Processes all data in the fundamental_raw database.
    Returns: List of dataframes with factors calculated.
    """
    query = "SELECT * FROM fundamental_raw" \
            " WHERE dimension='ARQ'" \
            "ORDER BY calendardate ASC"
    cols, response = su.execute_query(query)

    data = convert_database_to_df(cols, response)
    calculate_all_factors(data)
    return data
