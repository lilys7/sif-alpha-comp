import datetime
import warnings
from functools import reduce
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
import psycopg2

from sif.configs.config import DataStruct
from sif.configs.db_config import (ALL_FACTORS, CONNECTION_PARAMS,
                                   CUSTOM_KWARGS, FACTOR_TYPES, TABLE_INFO)

array_1d = Union[List, Tuple, pd.Series, np.ndarray]
date_obj = Union[datetime.datetime, datetime.date]


def deprecated(message):
    def deprecated_decorator(func):
        def deprecated_func(*args, **kwargs):
            warnings.warn(
                "{} is a deprecated function. {}".format(func.__name__, message),
                category=DeprecationWarning,
                stacklevel=2
            )
            warnings.simplefilter('default', DeprecationWarning)
            return func(*args, **kwargs)
        return deprecated_func
    return deprecated_decorator


@deprecated(
    "sifinfra.sif_utils is a deprecated module and will be removed in a future version of sif. "
    "Please remove calls to this module and replace them with alternatives from siftools.data_utils"
)
def execute_query(
        query: str, params: array_1d = None, commit: bool = False
) -> Tuple:
    """Connects to the PostgreSQL database and executes a specified query.

    This query should be specified as a string and can contain placeholders.
    If placeholders are used, the second parameter should be a tuple of
    values to substitute into the query string.

    See the Psycopg2 documentation for more info:
    https://www.psycopg.org/docs/usage.html

    If the database will be modified by the query (i.e. INSERT) the third
    commit parameter should be set to True.

    Args:
        query: The entire SQL query (can contain placeholders)
        params: Values for each placeholder in the query
        commit: Whether to commit the changes to the database

    Returns:
        A tuple pair consisting of a list of column names and the results of
        the query. The results are a list of tuples, each corresponding to a
        table row. If the request fails or does not return a value,
        returns None.
    """

    col_names = None
    results = None
    with psycopg2.connect(**CONNECTION_PARAMS) as conn:
        cur = conn.cursor()
        cur.execute(query, params)  # Execute query

        # Check for null response
        if cur.description is None:
            return None

        # Get column names from response
        col_names = [desc.name for desc in cur.description]

        results = cur.fetchall()  # Get queried data

        if commit:
            conn.commit()

        cur.close()

    if results:
        return col_names, results

    return None


def write_data(df: pd.DataFrame, table_name: str, cur=None, conn=None):
    """Writes dataframe into table

    Args:
        df: dataframe to be written into table
        table_name: name of desired table
        cur: pyodbc cursor to be used. If none, temporary connection is used
        conn: pyodbc connection to be used
              If none, temporary connection will be used
    """
    # TODO: Fix this function and make sure it uses execute query (Andrew)
    # TODO: Make this function return integer, 0 on success (Ryan)

    # Write each row to database
    rows = list(df.itertuples(index=False))
    for row in rows:
        # Create list of names of columns that don't have null values
        columns = [field for field in row._fields if getattr(row, field)]

        # Drop null values from row by only selecting from columns without null vals
        row_drop_null = tuple([getattr(row, column) for column in columns])

        # Set flags for row objects and column names to be passed into SQL query
        columns_str = ", ".join(columns)
        sub_str = "%s," * len(row_drop_null)
        sub_str = sub_str[:-1]

        # Execute SQL query
        query = f"INSERT INTO {table_name} ({columns_str}) VALUES ({sub_str});"
        cur.execute(query, row_drop_null)

    # close connection
    conn.commit()
    cur.close()
    conn.close()


def get_metadata(
        tickers: Optional[Union[str, array_1d]] = None,
        attributes: Optional[array_1d] = None,
) -> pd.DataFrame:
    """Gets data from the metadata table."""

    table_name = 'metadata'
    # Keeps track of SQL WHERE conditions
    ticker_conds = []
    # Keeps track of placeholder values
    query_params = []

    # Add WHERE conditions for each ticker
    if tickers is not None:
        if isinstance(tickers, (list, tuple)):
            for t in tickers:
                ticker_conds.append("ticker = %s")
                query_params.append(t)
        else:
            ticker_conds.append("ticker = %s")
            query_params.append(tickers)

    # Build the query and execute it
    ticker_query = " OR ".join(ticker_conds)

    # Build attributes string
    if not attributes:
        attr_string = '*'
    else:
        attributes = set(attributes).union({'ticker'})
        attr_string = ','.join(attributes)

    # Build full query string
    query = f"SELECT {attr_string} FROM {table_name}"
    if ticker_query:
        query += f" WHERE {ticker_query};"

    cols, response = execute_query(query, params=query_params)

    # If the query was successful, convert and return
    if response:
        df = pd.DataFrame(data=response, columns=cols)
        df.drop_duplicates(subset=['ticker'], keep='last', inplace=True)
        return df

    return None


def get_data(table_name: str, tickers: Optional[Union[str, array_1d]] = None,
             start_date: Optional[date_obj] = None,
             end_date: Optional[date_obj] = None,
             attributes: Optional[array_1d] = None
             ) -> pd.DataFrame:
    """Gets data from either the equity or fundamental table.

    Filtering by ticker, attributes (e.g. close price for equity, or p/e for
    fundamental), or start/end dates are optional. If the ticker is a string,
    only data for that ticker will be queried. If the ticker is a list/tuple
    of strings, data for all the tickers will be queried. If no arguments are
    specified, the entire equity table is returned.

    Args:
        table_name: Gets data from either the equity or fundamental table
        tickers: Gets data for only this ticker or list of tickers.
        attributes: Gets data for columns corresponding to list of attributes
        start_date: Gets data from after this date (inclusive)
        end_date: Gets data from before this date (inclusive)
    Returns:
        A dataframe of the requested table data.
        If the database query fails, returns None.
    """

    # Keeps track of SQL WHERE conditions
    ticker_conds = []
    date_conds = []
    # Keeps track of placeholder values
    query_params = []
    # date column name
    date_col_name = 'datekey' if table_name in [
        'fundamental', 'fundamental_raw'] else 'date'

    # Add WHERE conditions for each ticker
    if tickers:
        if isinstance(tickers, (list, tuple)):
            for t in tickers:
                ticker_conds.append("ticker = %s")
                query_params.append(t)
        else:
            ticker_conds.append("ticker = %s")
            query_params.append(tickers)

    # Add WHERE conditions for the start and end date
    if start_date:
        date_conds.append(date_col_name + " >= %s")
        query_params.append(start_date)
    if end_date:
        date_conds.append(date_col_name + " <= %s")
        query_params.append(end_date)

    # Build the query and execute it
    ticker_query = " OR ".join(ticker_conds)
    date_query = " AND ".join(date_conds)

    # Build attributes string
    if not attributes:
        attr_string = '*'
    else:
        attributes = set(attributes).union({date_col_name, 'ticker'})
        attr_string = ','.join(attributes)

    # Construct WHERE clause for query string
    query = f"SELECT {attr_string} FROM {table_name}"
    if ticker_query and date_query:
        query += f" WHERE ({ticker_query}) AND {date_query}"
    elif ticker_query:
        query += f" WHERE {ticker_query}"
    elif date_query:
        query += f" WHERE {date_query}"

    # if table is fundmental_raw, we also need to filter on dimension
    if table_name == 'fundamental_raw':
        if not (ticker_query or date_query):
            query += " WHERE dimension = \'ARQ\'"
        else:
            query += " AND dimension = \'ARQ\'"
    query += ";"

    cols, response = execute_query(query, params=query_params)

    # If the query was successful, convert and return
    if response:
        df = pd.DataFrame(data=response, columns=cols)
        df.drop_duplicates(
            subset=['ticker', date_col_name], keep='first', inplace=True
        )
        return df

    return None


def get_fundamental_data_day(
        tickers: Optional[Union[str, array_1d]] = None,
        date: Optional[date_obj] = None,
        attributes: Optional[array_1d] = None,
        day_threshold: int = 252,
        table_name: str = 'fundamental_raw',
) -> pd.DataFrame:
    """get_fundamental_data, but gets the nearest fundamental data point for
    a single day. This is the same as querying from a table with
    forward-filled values (daily).
    """

    # Keeps track of SQL WHERE conditions
    ticker_conds = []
    # Keeps track of placeholder values
    query_params = []
    # date column name

    # Add WHERE conditions for each ticker
    if tickers is not None:
        if isinstance(tickers, (list, tuple)):
            for t in tickers:
                ticker_conds.append("ticker = %s")
                query_params.append(t)
        else:
            ticker_conds.append("ticker = %s")
            query_params.append(tickers)

    # Build ticker query
    ticker_query = " OR ".join(ticker_conds)
    ticker_query = f"AND ({ticker_query})" if ticker_query else ""

    # Build attributes string
    if not attributes:
        attr_string = '*'
    else:
        attributes = set(attributes).union({'ticker', 'datekey'})
        attr_string = ','.join(attributes)

    # Build full query
    query = f"""WITH summary AS (
                    SELECT {attr_string},
                        ROW_NUMBER() OVER(PARTITION BY ticker
                                                ORDER BY datekey DESC) AS rk
                    FROM {table_name}
                    where datekey <= '{date}'
                    {ticker_query}
                    AND dimension = \'ARQ\'
                )
                SELECT s.*
                FROM summary s
                WHERE s.rk = 1
                ;
            """

    cols, response = execute_query(query, params=query_params)

    if response:
        df = pd.DataFrame(data=response, columns=cols)
        df.drop('rk', axis=1, inplace=True)
        date_diff = (date - pd.to_datetime(df['datekey'])).dt.days
        df = df[date_diff <= day_threshold]
        return df

    return None


def get_fundamental_data(
        tickers: Optional[Union[str, array_1d]] = None,
        start_date: Optional[date_obj] = None,
        end_date: Optional[date_obj] = None,
        attributes: Optional[array_1d] = None,
        raw: bool = True,
) -> Dict[str, pd.DataFrame]:
    """Gets data from fundamental table and returns a dictionary of DataFrame
    keyed by attributes. Each of these DataFrame has tickers as columns and
    rows as dates and values of the attribute for that day

    If the ticker is a string, only data for that ticker will be queried
    If the ticker is array1d of strings, data for all  tickers will be queried
    If no arguments are specified, data from the entire equity table is returned

    Args:
        tickers: Gets data for only this ticker or list of tickers
        attributes: Gets data for columns corresponding to list of attributes
        start_date: Gets data from after this date (inclusive)
        end_date: Gets data from before this date (inclusive)
        raw: If true, data pulled from fundamental_raw table
             Otherwise data pulled from fundamental table
    Returns:
        A Dictionary of DataFrames keyed by attributes
    """
    # Query database for rows
    table_name = 'fundamental_raw' if raw else 'fundamental'

    response_df = get_data(
        table_name, tickers, start_date, end_date, attributes
    )

    # Covert to datetime
    response_df['datekey'] = pd.to_datetime(response_df['datekey'])

    # Check if response_df is None and throw error
    if response_df is None:
        raise TypeError("Response from query was None")

    # Sort on date
    response_df.sort_values(['datekey'], inplace=True)

    # Set date as index
    response_df.set_index('datekey', inplace=True)

    # Get attributes that are not date and ticker columns
    non_date_ticker_attr = response_df.drop(['ticker'], axis=1).columns

    return create_attribute_dictionary(response_df, non_date_ticker_attr)


def get_fundamental_filled(
        tickers: Optional[Union[str, array_1d]] = None,
        start_date: Optional[date_obj] = None,
        end_date: Optional[date_obj] = None,
        attributes: Optional[array_1d] = None,
        day_threshold: int = 365,
        dates: Optional[Union[array_1d, str]] = 'd',
) -> Dict[str, pd.DataFrame]:
    """Pulls data from fundamental_raw table by first finding the most recent
    data, and then forward filling any missing data

    Args:
        tickers: Gets data for only this ticker or list of tickers
        start_date: Gets data from after this date (inclusive)
        end_date: Gets data from before this date (inclusive)
        attributes: Gets data for columns corresponding to list of attributes
        day_threshold: Threshold for recent data. Default is 365 days. If data is not found in that range for a given
                       ticker, that ticker's fill data wil be replaced with NaN
        dates: Dates to reindex data for. Default is 'd' for daily (trading days only). If none no resampling will be
               done. Otherwise, if dates or resampling string are provided, output will be processed
               by resample_index_dict before returning
    Returns:
        A Dictionary of DataFrames keyed by attributes
    """
    # Get initial clean data
    initial_data = get_fundamental_data_day(
        tickers, start_date, attributes, day_threshold=day_threshold
    )
    # Make tickers columns and attributes as the index
    initial_data.index = initial_data['ticker']
    initial_data.drop('ticker', axis=1, inplace=True)
    initial_data = initial_data.transpose()

    # Get the rest of the data
    fund_data = get_fundamental_data(tickers, start_date, end_date, attributes)

    # If clean data was not found for certain tickers, add NaN in their place
    initial_tickers = set(initial_data.columns)
    fund_attr = list(fund_data.keys())[0]
    fund_tickers = set(fund_data[fund_attr].columns)
    all_tickers = initial_tickers | fund_tickers
    initial_missing = all_tickers - initial_tickers

    initial_missing_data = np.full(
        (initial_data.shape[0], len(initial_missing)), np.nan)
    initial_missing_df = pd.DataFrame(
        initial_missing_data, columns=list(initial_missing), index=initial_data.index)

    # Construct full initial dataframe with NaNs from the missing tickers
    full_initial = pd.concat([initial_data, initial_missing_df], axis=1)
    full_initial = full_initial.reindex(sorted(full_initial.columns), axis=1)

    # Store original indexes
    idxs = [fund_data[attr].index for attr in attributes]
    # For each attribute, set the first day as the clean initial data for all
    # tickers, forward fill, and then reindex using the original index
    for attr in attributes:
        attr_missing = all_tickers - set(fund_data[attr].columns)
        if attr_missing:
            attr_missing_data = np.full(
                (fund_data[attr].shape[0], len(attr_missing)), np.nan)
            attr_missing_df = pd.DataFrame(
                attr_missing_data, columns=list(attr_missing), index=fund_data[attr].index)
            fund_data[attr] = pd.concat(
                [fund_data[attr], attr_missing_df], axis=1)
            fund_data[attr] = fund_data[attr].reindex(
                sorted(fund_data[attr].columns), axis=1)

        cols = fund_data[attr].columns
        fund_data[attr].loc[start_date] = full_initial.loc[attr, cols]
        fund_data[attr].sort_index(inplace=True)
        fund_data[attr].fillna(method='ffill', inplace=True)

    if dates is not None:
        if isinstance(dates, str):
            if dates.casefold() == 'd':
                dates = get_trading_days(start_date, end_date)
            else:
                dates = pd.Series(index=[start_date, end_date]).resample(
                    dates).ffill().index.to_pydatetime()
                start_arr = np.array([start_date, end_date])
                dates = np.unique(np.concatenate([start_arr, dates]))
                dates = dates[dates <= end_date]
        fund_data = resample_index_dict(fund_data, dates, True)
    else:
        # Otherwise, restore original indexes
        for idx, attr in zip(idxs, attributes):
            fund_data[attr] = fund_data[attr].loc[idx]
    return fund_data


def get_equity_data(
        tickers: Optional[Union[str, array_1d]] = None,
        start_date: Optional[date_obj] = None,
        end_date: Optional[date_obj] = None,
        attributes: Optional[array_1d] = None,
        raw: bool = True,
) -> Dict[str, pd.DataFrame]:
    """Gets data from equity table and returns a dictionary of DataFrame
    keyed by attributes. Each of these DataFrame has tickers as columns and
    rows as dates and values of the attribute for that day

    If the ticker is a string, only data for that ticker will be queried
    If the ticker is a array1d of strings, data for the tickers will be queried
    If no arguments are specified, data from the entire equity table is returned

    Args:
        tickers: Gets data for only this ticker or list of tickers
        attributes: Gets data for columns corresponding to list of attributes
        start_date: Gets data from after this date (inclusive)
        end_date: Gets data from before this date (inclusive)
        raw: If true, data pulled from equity_raw table
             Otherwise data pulled from equity table
    Returns:
        A Dictionary of DataFrames keyed by attributes.
    """

    table_name = 'equity_raw' if raw else 'equity'

    # Query database for rows
    response_df = get_data(
        table_name, tickers, start_date, end_date, attributes
    )
    response_df['date'] = pd.to_datetime(response_df['date'])

    # Check if response_df is None and throw error
    if response_df is None:
        raise TypeError("Response from query was None")

    # Sort on date
    response_df.sort_values(['date'], inplace=True)

    # Set date as index
    response_df.set_index('date', inplace=True)

    # Get attributes that are not date and ticker columns
    non_date_ticker_attr = response_df.drop(['ticker'], axis=1).columns

    return create_attribute_dictionary(response_df, non_date_ticker_attr)


def create_attribute_dictionary(
        df: pd.DataFrame, attributes: array_1d
) -> Dict[str, pd.DataFrame]:
    """Takes Dataframe with attributes as columns and returns a dictionary of
    DataFrames. The DataFrames in the dictionary have specified index (e.g.
    date) and specified columns (e.g. tickers).

    Args:
        df: Pandas DataFrame with attributes in the the columns
        attributes: list of attributes for keys in the dictionary,
                    these must be columns in the DataFrame
    Returns:
        Dictionary of DataFrames keyed by attribute whose index and
        columns were given as parameters and values are the attribute value.
    """
    df_dict = {}
    # split up by attribute, shape it so tickers are columns
    for attr in attributes:
        attr_df = df[['ticker', attr]].pivot(columns='ticker', values=attr)
        df_dict[attr] = attr_df.reindex(
            sorted(attr_df.columns), axis=1
        )  # sort by columns by ticker symbol

    return df_dict


def merge_price_fundmental(
        price_df: pd.DataFrame, fund_df: pd.DataFrame
) -> pd.DataFrame:
    """Takes a price universe and fundamental universe and merges + forward
    fills into one df

    Args:
        price_df: dataframe with price information
        fund_df: dataframe with fundamental information
    Returns:
        dataframe merged and forward filled to have price and fundamental
        information together
    """

    # rename datekey to date to allow merge
    fund_df.rename(columns={'datekey': 'date'}, inplace=True)

    price_df.sort_values(['ticker', 'date'], inplace=True)
    fund_df.sort_values(['ticker', 'date'], inplace=True)

    # merge two tables on ticker and date
    merged = pd.merge(
        price_df,
        fund_df,
        how='outer',
        on=['ticker', 'date'],
        suffixes=['_price', ''],
    )

    # forward fill fundmental columns
    merged[fund_df.columns] = merged.groupby('ticker')[fund_df.columns].fillna(
        method='ffill'
    )

    # drop rows of just fundamental data
    merged.dropna(subset=price_df.columns, inplace=True, how='all')
    return merged


def get_data_by_universe(universe_size: int, attributes: array_1d,
                         start_date: date_obj, end_date: date_obj,
                         table_name: str) -> pd.DataFrame:
    """Queries data from specified table for input size universe getting data
    for tickers in the top marketcap

    Args:
        universe_size: TOP N in marketcap
        attributes: attributes to query for
        start_date: start date in query format
        end_date: end date in query format
        table_name: name of table to pull data from
    Returns:
        dataframe of data from query
    """

    # get tickers in universe
    tickers = get_universe_tickers(universe_size, start_date, end_date)
    data = get_data(
        table_name=table_name,
        tickers=tickers,
        attributes=attributes,
        start_date=start_date,
        end_date=end_date,
    )
    return data


def true_false_table(quarterly_table: pd.DataFrame, n: int) -> pd.DataFrame:
    """Translates a quarterly table with fundmental data for tickers and returns
    a data frame with true and false values depending on if the company is in
    the top N in that fundmanetal factor for that quarter.

    Args:
        quarterly_table: table indexed by date and columns of tickers with
                         fundamental data in the cells
        n: nubmer of tickers to slice by
    Returns:
        dataframe with index as quarterly cutoff dates and columns as
        tickers with true if they are in the top N within the quarterly
        table for that date something of the form:
                ticker1	ticker2	ticker3 ticker4
        date1   True    True    False   False
        date2   True	True	False	False
        date3	False	False	True	True
    """
    # Make dataframe with same index and columns as quarterly_table w/ all false
    true_false_df = pd.DataFrame(
        index=quarterly_table.index, columns=quarterly_table.columns
    )
    true_false_df.fillna(False, inplace=True)

    # For each row in quarterly table
    for idx, row in quarterly_table.iterrows():
        row = row.astype(float)
        # get list of top tickers for that quarter
        top_tickers = row.sort_values(ascending=False).iloc[:n].index.values

        # change value to true for top_tickers for this quarter
        true_false_df.loc[idx][top_tickers] = True
    return true_false_df


def get_trading_days(
        start_date: Optional[date_obj] = None, end_date: Optional[date_obj] = None
) -> pd.Series:
    """Returns the trading days found in the equity_raw table in the given
    date range

    Args:
        start_date: Beginning of date range
        end_date: End of date range
    Returns:
        Series of datetime objects in the date range
    """
    # Create query for distinct dates
    query = 'SELECT DISTINCT(date) FROM equity_raw'
    date_conds = []
    query_params = []

    if start_date:
        date_conds.append("date >= %s")
        query_params.append(start_date)
    if end_date:
        date_conds.append("date <= %s")
        query_params.append(end_date)
    date_query = " AND ".join(date_conds)

    # Add WHERE clause to specify date range
    if date_query:
        query += f" WHERE {date_query}"
    cols, response = execute_query(query, query_params)

    # Get dates from response and convert to datetime
    dates = pd.to_datetime(sorted([item[0] for item in response]))
    return dates


def trading_days_to_date(
        date: date_obj, n: int, lookback: bool = True
) -> date_obj:
    """Calculates the date that is N trading days from the given date

    Args:
        date: Initial date to compare to
        n: number of trading days away from the given date
        lookback: whether to return forward looking, or backward looking date
    """
    # TODO: Instead of filtering after query, change this so it only queries
    #       the necessary date range (Ryan)
    dates = get_trading_days()
    dates = dates[dates < date] if lookback else dates[dates > date]

    if dates.shape[0] < n:
        raise Exception(f"{n} days is out of range for this dataset.")

    dates = dates.sort_values().to_list()
    # If lookback, grab date from end, otherwise grab it from beginning
    return dates[-n] if lookback else dates[n - 1]


def dates_to_trading_days(
        start_date: Optional[date_obj] = None, end_date: Optional[date_obj] = None
) -> int:
    """Calculates the number of trading days between start_date and end_date
    inclusive

    Args:
        start_date: Beginning of date range
        end_date: End of date range
    Returns:
        number of trading days in the given date range
    """
    dates = get_trading_days(start_date, end_date)
    return dates.shape[0]


def resample_index(
        data: pd.DataFrame, index: array_1d, fill: bool = True
) -> pd.DataFrame:
    """Reindexes the data to use the passed through index.
    The intersection of data.index and index must not be empty.

    Args:
        data: Input data to resample index for
        index: New index for the dataset
        fill: Whether or not to perform forward filling on the resampled data
    Return:

    """
    if not set(data.index).intersection(set(index)):
        raise Exception("Data index does not overlap with new index.")

    comb_index = sorted(set(list(data.index) + list(index)))
    if isinstance(data, pd.Series):
        full = pd.Series(index=comb_index)
    elif isinstance(data, pd.DataFrame):
        full = pd.DataFrame(index=comb_index, columns=data.columns)
    else:
        raise AttributeError(
            f"Data must be of type pd.DataFrame or pd.Series, got: {type(data)}")

    full.loc[data.index] = data
    full.sort_index(inplace=True)
    if fill:
        full.fillna(method='ffill', inplace=True)
    return full.loc[index]


def resample_index_dict(
        data_dict: Dict[Any, pd.DataFrame], index: array_1d, fill: bool = True
) -> Dict[Any, pd.DataFrame]:
    """Performs index resampling on dictionary of dataframes

    Args:
        data_dict: input dictionary of dataframes to resample index of
        index: New index for dataset
        fill: Whether or not to perform forward filling on the resampled data
    """
    resampled = {}
    for name, dataframe in data_dict.items():
        resampled[name] = resample_index(dataframe, index, fill)
    return resampled


def get_tickers_matching_meta(meta_dict: Optional[Dict[str, Union[List[Any], Any]]] = None) -> Optional[List[str]]:
    """Selects tickers from metadata table which match the provided metadata dictionary

    Args:
        meta_dict: The structure of the meta_dict is a dictionary where the keys are metadata attributes and the
                   corresponding values are equality matches for that attribute. Values can also be a list to be joined
                   with "or" in the query. Default None.

    Returns:
        tickers matching the specified meta_dict. None if meta_dict is None.
    """
    def _get_query(column, vals):
        if isinstance(vals, (list, tuple)):  # If list, join them with "or"
            query = ' | '.join(f"({column} == \"{val}\")" for val in vals)
            return f"({query})"
        else:  # Else just return the single value query
            return f"({column} == \"{vals}\")"

    if meta_dict is not None:
        metadata = get_data_main(set(meta_dict.keys()), enforce_dtype='ticker')
        metadata = pd.DataFrame(metadata).dropna().astype(str)
        pd_query = ' & '.join(_get_query(k, v) for k, v in meta_dict.items())
        metadata = metadata.query(pd_query)
        # Get remaining tickers after query filter
        tickers = metadata.index.unique().tolist()
    else:
        tickers = None
    return tickers


def get_universe_on_day(
        dates: Union[date_obj, array_1d], n: int, meta_dict: Optional[Dict[str, Union[List[Any], Any]]] = None
) -> Union[pd.Series, pd.DataFrame]:
    """Gets the top N tickers by marketcap on each date

    Args:
        dates: datetime object or list of datetime objects
        n: size of universe
        meta_dict: If provided, tickers will only be included if they match the given metadata.
                   See sif.siftools.sif_utils.get_tickers_from_meta_dict for more details

    Returns:
        1xN series if single date, or len(date)xN dataframe if list
    """
    tickers = get_tickers_matching_meta(meta_dict)
    if tickers is not None and len(tickers) < n:
        raise ValueError(
            f"Only found {len(tickers)} matching the given meta_dict. Cannot build universes of size {n}")

    is_list = isinstance(dates, (tuple, list, np.ndarray, pd.Series))
    if is_list:
        dates = pd.to_datetime(dates).sort_values().tolist()
        dates_pad = pd.Series(
            [dates[0] - datetime.timedelta(days=i)
             for i in range(1, 21)] + dates
        ).sort_values()
        marketcap = get_fundamental_filled(
            tickers, dates[0] - datetime.timedelta(days=20), dates[-1], ['marketcap'], dates=dates_pad,
        )['marketcap']

        output = pd.DataFrame(index=dates, columns=range(1, n + 1))
        for date in dates:
            output.loc[date] = pd.Series(
                marketcap.loc[date].nlargest(n).index
            ).tolist()
    else:
        marketcap = get_fundamental_data_day(tickers, dates, ['marketcap'])
        marketcap.index = marketcap['ticker']
        marketcap = marketcap['marketcap']
        output = pd.Series(marketcap.nlargest(n).index)
    return output


def get_universe_tickers(
        n: int,
        start_date: date_obj,
        end_date: date_obj,
        meta_dict: Optional[Dict[str, Union[List[Any], Any]]] = None,
        make_filter: bool = False
) -> Union[List[str], Tuple[List[str], pd.DataFrame]]:
    """Returns a list of tickers of the top N stocks by market cap for at least
    one day between start and end date

    Args:
        start_date: datetime object of start date
        end_date: date time object of end date
        n: Top N companies to slice for each quarter
        meta_dict: If provided, tickers will only be included if they match the given metadata.
                   See sif.siftools.sif_utils.get_tickers_from_meta_dict for more details
        make_filter: If true, boolean dataframe is created to show possible
                     future bias in dataset. More specifically, booleans
                     correspond to the dates each individual ticker is actually
                     in top_n. This changes output to Tuple when true.

    Returns:
        list of tickers in the Top N marketcap between start end date
    """
    tickers = get_tickers_matching_meta(meta_dict)
    if tickers is not None and len(tickers) < n:
        raise ValueError(
            f"Only found {len(tickers)} matching the given meta_dict. Cannot build universes of size {n}")

    dates = get_trading_days(start_date, end_date)
    marketcap = get_fundamental_filled(
        tickers, start_date, end_date, ['marketcap'], dates=dates
    )['marketcap']

    top_df = pd.DataFrame(index=dates, columns=range(n))
    # For each date in the date range, add the tickers in the top N to a se
    for date in dates:
        top_n = pd.Series(marketcap.loc[date].nlargest(n).index).tolist()
        top_df.loc[date] = top_n

    tickers = np.unique(top_df.values.flatten())

    if make_filter:
        filter_df = pd.DataFrame(index=dates, columns=tickers)
        # For each date, check what tickers are in top n
        for date in dates:
            filter_df.loc[date] = np.isin(tickers, top_df.loc[date].values)
        return list(tickers), filter_df
    return list(tickers)


def get_sp_close(start_date: date_obj, end_date: date_obj) -> pd.Series:
    """temporary function to get S&P500 closing prices

    Args:
        start_date: Beginning of date range for data
        end_date: End of date range for data
    Returns:
        Series of close prices
    """
    # TODO: Get more reliable data source (Ryan)
    api_key = '24XHLRJWJKXJBSSA'
    base_url = (
        'https://www.alphavantage.co/query?function='
        'TIME_SERIES_DAILY_ADJUSTED&symbol='
    )
    functions = '&symbol=SPY&apikey={}&datatype=csv&outputsize=full'.format(
        api_key
    )
    full_url = base_url + functions
    sp500_data = pd.read_csv(full_url)[
        ['timestamp', 'adjusted_close', 'dividend_amount']
    ]
    sp500_data.rename(
        columns={
            'timestamp': 'date',
            'adjusted_close': 'close',
            'dividend_amount': 'dividend',
        },
        inplace=True,
    )
    sp500_data['date'] = pd.to_datetime(sp500_data['date'])
    sp500_data.sort_values('date', inplace=True)
    sp500_data = sp500_data[
        (sp500_data['date'] >= start_date) & (sp500_data['date'] <= end_date)
    ]
    sp500_data.index = sp500_data['date']
    return sp500_data['close']


# Don't know how else to do w/o circular import
TABLE_INFO['fundamental_raw']['custom_load'] = get_fundamental_filled


def get_table_factors(factors):
    factors = set(factors)
    table_factors = {}
    for table in TABLE_INFO:
        cols = factors.intersection(TABLE_INFO[table]['factors'])
        if cols:
            table_factors[table] = cols
    return table_factors


def _custom_load(table, factors, start_date, end_date, tickers) -> DataStruct:
    """Handles execution of custom loading functions for get_data_main

    Args:
        table: name of table with custom loading function
        factors: factors needed from the specified table
        start_date: start date for data range
        end_date: end data for data range
        tickers: tickers to pull data for, if applicable

    Returns:
        DataStruct resulting from executing the custom loading function with the proper parameters
    """
    # Must provide mapping for keyword arguments
    if TABLE_INFO[table]['kwargs_map'] is None:
        raise ValueError(
            f"Attempted to use custom loading function for {table} table, but no kwargs"
            f" map was provided in the config"
        )
    load_func = TABLE_INFO[table]['custom_load']
    k_map = TABLE_INFO[table]['kwargs_map']

    kwargs = {}
    # For each parameter, if the loading function uses that parameter, find the corresponding keyword mapping for it
    for kwarg, val in zip(CUSTOM_KWARGS, (factors, start_date, end_date, tickers)):
        if kwarg in k_map:
            keyword = k_map[kwarg]
            kwargs[keyword] = val

    return load_func(**kwargs)


def get_data_main(
        factors: Optional[Iterable[str]] = None,
        start_date: Optional[date_obj] = None,
        end_date: Optional[date_obj] = None,
        tickers: Optional[List[str]] = None,
        enforce_dtype: Optional[Union[str, List[str]]] = None
) -> DataStruct:
    """Main query function for pulling any factor from SIF database

    This method assumes factors are unique to one table. If a factor appears in more than one table, this function
    will have unexpected behavior.


    Args:
        factors: List of factors to pull from database
        start_date: start date of the range to pull data for
        end_date: end date of the range to pull data for
        tickers: what tickers, if any, to pull data for
        enforce_dtype: If provided, will ensure that the factors provided match the provided dtype(s)

    Returns:
        Will return a dictionary where keys are the provided factor names and the corresponding values is the data
        pulled from the database for that factor. Factors that use ticker in their query will be converted to a wide
        format and added as a dataframe. All other factors will only be queried on date and will return a series for
        each factor.
    """
    if factors is None:
        factors = ALL_FACTORS
    if enforce_dtype is not None:
        if isinstance(enforce_dtype, str):
            enforce_dtype = [enforce_dtype]
        for dtype in enforce_dtype:
            if dtype not in ('frame', 'series', 'ticker'):
                raise AttributeError(
                    f"Error when attempting to enforce dtype(s). Unexpected dtype encountered: {dtype}"
                )
        for factor in factors:
            if FACTOR_TYPES[factor] not in enforce_dtype:
                raise ValueError(
                    f"Invalid factor encountered when enforcing dtype(s): {factor}\n{factor} has type"
                    f" {FACTOR_TYPES[factor]}, but the enforced dtype(s) are: {enforce_dtype}"
                )

    # Separates the factors into their respective tables
    factors = set(factors)
    table_factors = get_table_factors(factors)

    # Makes sure all factors are accounted for
    found_factors = reduce(lambda s, e: s | set(
        e), table_factors.values(), set())
    if found_factors != factors:
        raise AttributeError(
            f"Was not able to find all factors in the database's tables.\nMissing: {factors - found_factors}"
        )

    trading_days = get_trading_days(start_date, end_date)
    ticker_query = ' OR '.join(
        ["ticker = %s"] * len(tickers)) if tickers is not None else ""
    output = {}
    for table in table_factors:
        if TABLE_INFO[table]['custom_load'] is not None:
            data = _custom_load(
                table, table_factors[table], start_date, end_date, tickers)
            output.update(data)
            continue

        # Build query for dates # TODO: Could be generalized with some finessing, or standardize date column
        date_col = TABLE_INFO[table]['date_col']
        date_conds = []
        date_params = []
        if start_date is not None:
            date_conds.append(f"{date_col} >= %s")
            date_params.append(start_date)
        if end_date is not None:
            date_conds.append(f"{date_col} <= %s")
            date_params.append(end_date)
        date_query = " AND ".join(date_conds)

        data_type = TABLE_INFO[table]['data_type']
        if data_type == 'frame':  # primary key is [ticker, date_col]
            base_query = f"SELECT {','.join(table_factors[table].union({'ticker', date_col}))} FROM {table}"
            # If uses tickers then we know output will be dataframe for each output where cols = tickers, index = dates
            if ticker_query and date_query:
                query = f"{base_query} WHERE ({ticker_query}) AND {date_query}"
                params = tickers + date_params
            elif ticker_query:
                query = f"{base_query} WHERE {ticker_query}"
                params = tickers
            elif date_query:
                query = f"{base_query} WHERE {date_query}"
                params = date_params
            else:
                query = base_query
                params = []
            cols, data = execute_query(query, params)

            # Format output into DataFrame and set index as appropriate
            data = pd.DataFrame(data, columns=cols)
            data[date_col] = pd.to_datetime(data[date_col])
            data = data.drop_duplicates(
                subset=["ticker", date_col], keep="first")
            data = data.sort_values(date_col).set_index(date_col)

            # Convert to dictionary of factors, {factor: pd.DataFrame}, and add to output
            data = create_attribute_dictionary(data, table_factors[table])
            data = resample_index_dict(data, trading_days, True)
            output.update(data)
        elif data_type == 'series':  # primary key is date column
            base_query = f"SELECT {','.join(table_factors[table].union({date_col}))} FROM {table}"
            # If table does not use tickers, output will be dataframe where each column is a factor, index = dates
            if date_query:
                query = f"{base_query} WHERE {date_query}"
                params = date_params
            else:
                query = base_query
                params = []
            cols, data = execute_query(query, params)

            # Format output into DataFrame and set index to dates
            data = pd.DataFrame(data, columns=cols)
            data = data.drop_duplicates(subset=[date_col], keep="first")
            data = data.sort_values(date_col).set_index(date_col)

            # Convert to dictionary of factors, {column: series}, and add to output
            data = data.to_dict(orient='series')
            data = resample_index_dict(data, trading_days, True)
            output.update(data)
        elif data_type == 'ticker':  # primary key is ticker column
            base_query = f"SELECT {','.join(table_factors[table].union({'ticker'}))} FROM {table}"
            if ticker_query:
                query = f"{base_query} WHERE {ticker_query}"
                params = list(tickers)
            else:
                query = base_query
                params = []
            cols, data = execute_query(query, params)

            # Format output into DataFrame and set index to tickers
            data = pd.DataFrame(data, columns=cols)
            data = data.drop_duplicates(subset=['ticker'], keep='last').sort_values(
                'ticker').set_index('ticker')

            # Convert to dictionary of factors, {column: series}, and add to output
            data = data.to_dict(orient='series')
            output.update(data)
        else:
            raise ValueError(
                f"Invalid data_type for table: {table}. Does not support processing {data_type} type!")

    # Make sure all factors were queried and added to output properly
    if factors - set(output.keys()):
        missing = factors - set(output.keys())
        raise ValueError(
            f"Failed to pull all factors from database.\nFailed with: {missing}. Please report this issue")
    return output


def guess_factor_type(data: Union[pd.Series, pd.DataFrame], factor: Optional[str] = None):
    """Basic function for detecting the datatype of an input

    Uses indexes and dimensions to fit datasets into either: 'frame', 'series', or 'ticker'

    Args:
        data: provided data to categorize into data type
        factor: If available, provide factor name to look up datatype from config

    Returns:
        string of 'frame', 'series', or 'ticker' corresponding to type the data fits
    """
    if factor is not None and factor in FACTOR_TYPES:
        return FACTOR_TYPES[factor]
    if data.ndim == 1:
        if isinstance(data.index, pd.core.indexes.datetimes.DatetimeIndex):
            return 'series'
        elif isinstance(data.index, pd.core.indexes.base.Index) and isinstance(data.index[0], str):
            return 'ticker'
        else:
            raise ValueError(
                f"Error while guessing type, data is 1 dimensional but does not have datetime index or ticker index!\n"
                f"Index: {type(data.index)}"
            )
    elif data.ndim == 2:
        if isinstance(data.index, pd.core.indexes.datetimes.DatetimeIndex):
            return 'frame'
        else:
            raise ValueError(
                f"Error while guessing type, data is 2 dimensional but does not have datetime index!\n"
                f"Index: {type(data.index)}"
            )
    else:
        raise ValueError(
            f"Error while guessing type, data must be 1 or 2 dimensional!\nDimensions: {data.ndim}"
        )
