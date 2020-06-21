import pandas as pd
import numpy as np
import datetime
import psycopg2
from typing import Union, Tuple, List, Dict, Any, Optional

array_1d = Union[List, Tuple, pd.Series, np.ndarray]
date_obj = Union[datetime.datetime, datetime.date]

CONNECTION_PARAMS = {
    'database': 'sif_infra',
    'user': 'backtesting',
    'password': 'SIF_Research_Backtesting',
    'host': '142.93.116.14',
    'port': '5431',
}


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
        table row. If the request fails, returns None.
    """

    col_names = None
    results = None
    with psycopg2.connect(**CONNECTION_PARAMS) as conn:
        cur = conn.cursor()
        cur.execute(query, params)  # Execute query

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

    # Keeps track of whether connection needs to be closed at end
    close = False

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
        if 'ticker' not in attributes:
            attributes = ['ticker'] + attributes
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
    date_col_name = (
        'date'
        if (table_name == 'equity' or table_name == 'equity_raw')
        else 'datekey'
    )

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
    # TODO: Currently attributes can only be a list. Add functionality for sets,
    #  tuples etc. https://gitlab.com/sif_quant_team/siftools/-/issues/1
    if not attributes:
        attr_string = '*'
    else:
        if date_col_name not in attributes:
            attributes = [date_col_name] + attributes
        if 'ticker' not in attributes:
            attributes = ['ticker'] + attributes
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
    if tickers:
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
        if 'ticker' not in attributes:
            attributes = ['ticker'] + attributes
        if 'datekey' not in attributes:
            attributes = ['datekey'] + attributes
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
    dates: Optional[array_1d] = None,
) -> Dict[str, pd.DataFrame]:
    """Pulls data from fundamental_raw table by first finding the most recent
    data, and then forward filling any missing data

    Args:
        tickers: Gets data for only this ticker or list of tickers
        start_date: Gets data from after this date (inclusive)
        end_date: Gets data from before this date (inclusive)
        attributes: Gets data for columns corresponding to list of attributes
        day_threshold: threshold for recent data. Default is 365 days
                       If data is not found in that range for a given
                       ticker, that ticker's fill data wil be replaced with NaN
        dates: Dates to reindex data for. Default is None, no resampling will be
               done. Otherwise, if dates are provided, output will be processed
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
    fund_tickers = set(fund_data[list(fund_data.keys())[0]].columns)
    missing_tickers = fund_tickers - initial_tickers
    missing_data = np.full(
        (initial_data.shape[0], len(missing_tickers)), np.nan
    )
    missing_df = pd.DataFrame(
        missing_data, columns=missing_tickers, index=initial_data.index
    )

    # Construct full initial dataframe with NaNs from the missing tickers
    full_initial = pd.concat([initial_data, missing_df], axis=1)
    full_initial = full_initial.reindex(sorted(full_initial.columns), axis=1)

    # For each attribute, set the first day as the clean initial data for all
    # tickers, forward fill, and then reindex using the original index
    for attr in attributes:
        idx = fund_data[attr].index
        cols = fund_data[attr].columns
        fund_data[attr].loc[start_date] = full_initial.loc[attr, cols]
        fund_data[attr].sort_index(inplace=True)
        fund_data[attr].fillna(method='ffill', inplace=True)
        fund_data[attr] = fund_data[attr].loc[idx]

    if dates is not None:
        fund_data = resample_index_dict(fund_data, dates, True)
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
    df = df.drop_duplicates()  # somehow duplicate rows appear??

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


def generate_cutoff_dates_list(
    cutoff_dates: List[date_obj], start_date: date_obj, end_date: date_obj
) -> pd.Series:
    """Takes a start and end date and generates a list of the quarterly dates up
    to current cutoff date

    Args:
        cutoff_dates: list of datetime objects with month and day for quarterly
                      cutoffs
        start_date: datetime object of start date
        end_date: datetime object of end date
    Returns:
        datetime objects of all cutoff dates between start_date and end_date
    """
    start_year = start_date.year
    end_year = end_date.year

    cutoff_date_lst = []

    # for non end or start year add all quarters
    for i in range(start_year, end_year + 1):
        for cut_date in cutoff_dates:
            cut_date = cut_date.replace(year=i)
            if start_date < cut_date <= end_date:
                month = str(cut_date.month).zfill(2)
                day = str(cut_date.day).zfill(2)
                cutoff_date_lst.append('%s-%s-%s' % (i, month, day))
    return pd.to_datetime(cutoff_date_lst)


def insert_cutoff_dates(
    fund_df: pd.DataFrame,
    cutoff_dates: List[date_obj],
    start_date: date_obj,
    end_date: date_obj,
) -> Tuple:
    """Inserts cutoff dates as NaN rows into fund_df and return updated df

    Args:
        fund_df: dataframe of fundamental factor i.e marketcap indexed by date
                 and ticker columns
        cutoff_dates: list of datetime objects with month and day for quarterly
                      cutoffs
        start_date: datetime object of start date
        end_date: datetime object of end date
    Returns:
        dataframe with cutoff dates inserted into the index
    """

    # get all the quarter dates between start date and end date
    cutoff_date_lst = generate_cutoff_dates_list(
        cutoff_dates, start_date, end_date
    )

    # remove dates already in fund_df index
    diff_date_list = list(set(cutoff_date_lst) - set(fund_df.index))

    insert_df = pd.DataFrame(index=diff_date_list, columns=fund_df.columns)
    insert_df.index = pd.to_datetime(insert_df.index)

    return fund_df.append(insert_df).sort_index(), cutoff_date_lst


def generate_quarterly_table(
    fund_df: pd.DataFrame,
    cutoff_dates: List[date_obj],
    start_date: date_obj,
    end_date: date_obj,
) -> pd.DataFrame:
    """Generates a table with index as quarterly cutoff dates as index and
    values from forward fill on inserted fund_df

    Args:
        fund_df: dataframe of fundamental factor i.e marketcap indexed by date
                 and ticker columns
        cutoff_dates: list of datetime objects with month and day for quarterly
                      cutoffs
        start_date: datetime object of start date
        end_date: datetime object of end date
    Returns:
        dataframe with cutoff dates inserted into the index
    """
    # create table with quarterly cutoff dates inserted
    inserted, cutoff_dates = insert_cutoff_dates(
        fund_df, cutoff_dates, start_date, end_date
    )
    # forward fill and keep only quarterly cutoff dates
    quarterly_table = inserted.fillna(method='ffill').loc[cutoff_dates]
    return quarterly_table


def get_universe_tickers(
    n: int, start_date: date_obj, end_date: date_obj
) -> List[str]:
    """ Returns a list of tickers of the top N stocks by market cap for at least
    one quarter between start and end date

    Args:
        start_date: datetime object of start date
        end_date: date time object of end date
        n: Top N companies to slice for each quarter
    Returns:
        list of tickers in the Top N marketcap between start end date
    """

    # Create start and end date datetime objects
    start_date = pd.Timestamp(start_date)
    end_date = pd.Timestamp(end_date)

    # Get marketcap data for all tickers
    # TODO: Might have to buffer start_date to avoid NaN's at the beginning (Uro)
    fund_df = get_fundamental_data(
        tickers=None,
        attributes=['marketcap'],
        start_date=start_date,
        end_date=end_date,
    )['marketcap']
    # Quarterly cutoff dates
    # TODO: Make this a parameter (Uro)
    cutoff_dates = [
        datetime.datetime(2000, 3, 1),
        datetime.datetime(2000, 6, 1),
        datetime.datetime(2000, 9, 1),
        datetime.datetime(2000, 12, 1),
    ]

    # Create table of quarterly marketcaps
    quarterly_table = generate_quarterly_table(
        fund_df, cutoff_dates, start_date, end_date
    )

    # Add to set all tickers that are in top N at least one quarter between
    # start and end date
    tickers = set()
    for idx, row in quarterly_table.iterrows():
        row = row.astype(float)
        for value in row.sort_values(ascending=False).iloc[:n].index.values:
            tickers.add(value)

    return list(tickers)


def get_universe_tickers_new(
    n: int, start_date: date_obj, end_date: date_obj, make_filter: bool = False
) -> Union[List[str], Tuple[List[str], pd.DataFrame]]:
    """Returns a list of tickers of the top N stocks by market cap for at least
    one day between start and end date

    Args:
        start_date: datetime object of start date
        end_date: date time object of end date
        n: Top N companies to slice for each quarter
        make_filter: If true, boolean dataframe is created to show possible
                     future bias in dataset. More specifically, booleans
                     correspond to the dates each individual ticker is actually
                     in top_n. This changes output to Tuple when true.
    Returns:
        list of tickers in the Top N marketcap between start end date
    """
    dates = get_trading_days(start_date, end_date)
    marketcap = get_fundamental_filled(
        None, start_date, end_date, ['marketcap'], dates=dates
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
        return tickers.tolist(), filter_df
    return tickers.tolist()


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


def universe_quarterly_filter(
    n: int, start_date: date_obj, end_date: date_obj
) -> pd.DataFrame:
    """Returns a dataframe of true false values for when each ticker is in the
    top N marketcap

    Args:
        n: number of tickers to include in the universe
        start_date: start date mm/dd/yyyy
        end_date: end date mm/dd/yyyy
    Returns:
        true false dataframe indexed by quarter dates and columns of tickers
    """
    tickers = get_universe_tickers(n, start_date, end_date)

    # create datetime objects from string
    start_date = pd.Timestamp(start_date)
    end_date = pd.Timestamp(end_date)

    # TODO: Might have to buffer start_date to avoid NaN's at the beginning
    # get marketcap data
    fund_df = get_fundamental_data(
        tickers=tickers,
        attributes=['marketcap'],
        start_date=start_date,
        end_date=end_date,
    )['marketcap']

    # quarterly cutoff dates
    # TODO: Make this a parameter
    cutoff_dates = [
        datetime.datetime(2000, 3, 1),
        datetime.datetime(2000, 6, 1),
        datetime.datetime(2000, 9, 1),
        datetime.datetime(2000, 12, 1),
    ]
    quarterly_table = generate_quarterly_table(
        fund_df, cutoff_dates, start_date, end_date
    )

    return true_false_table(quarterly_table, n)


def forward_fill_from_quarterly(
    quarterly_table: pd.DataFrame, all_dates: array_1d
) -> pd.DataFrame:
    """Takes a DataFrame of quarterly values and creates a new DataFrame with
    specified dates and forward fills values from quarterly_table into new
    DataFrame.

    Args:
        quarterly_table: quarterly values indexed by dates and cols of tickers
        all_dates: all the dates to be used as the index new new DataFrame
    Returns:
        dataframe with all_dates as index and values forward filled from
        quarterly_table
    """
    # Create an index of the union of all_dates and quarter dates
    combined_index = set(list(all_dates) + list(quarterly_table.index.values))

    # Create DataFrame from quarterly_table
    full_df = pd.DataFrame(
        index=combined_index, columns=quarterly_table.columns
    )
    full_df.loc[quarterly_table.index] = quarterly_table.values
    full_df.sort_index(inplace=True)

    # Set new index and forward fill
    full_df.fillna(method='ffill', inplace=True)
    # Return just values from all dates
    return full_df.loc[all_dates]


def create_universe_filter(n: int, start_date: date_obj, end_date: date_obj,
                           tickers: Optional[Union[str, array_1d]] = None,
                           all_dates: Optional[array_1d] = None
                           ) -> pd.DataFrame:
    """Creates a DataFrame with dates as rows and columns as tickers and boolean
    values for whether that ticker is in the top N marketcap for that date

    Args:
        n: number of tickers in the universe
        start_date: datetime object or str
        end_date: datetime object or str
        tickers: list of tickers that are in the universe at some point
        all_dates: list of dates
    Returns:
        DataFrame of boolean values
    """
    quarterly_filter = universe_quarterly_filter(n, start_date, end_date)

    # Check optional parameters and if None query for them
    if tickers is None:
        tickers = get_universe_tickers(n, start_date, end_date)
    if all_dates is None:  # TODO: Use get trading days func (Ryan)
        all_dates = get_equity_data(
            tickers, start_date, end_date, attributes=['close']
        )['close'].index.values

    # TODO: figure out a better solution than backwards filling (Uro)
    return forward_fill_from_quarterly(quarterly_filter, all_dates).fillna(
        method='bfill'
    )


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
    full_df = pd.DataFrame(index=comb_index, columns=data.columns)

    full_df.loc[data.index] = data
    full_df.sort_index(inplace=True)
    if fill:
        full_df.fillna(method='ffill', inplace=True)

    return full_df.loc[index]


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


def get_universe_on_day(
    dates: Union[date_obj, array_1d], n: int
) -> Union[pd.Series, pd.DataFrame]:
    """Gets the top N tickers by marketcap on each date

    Args:
        dates: datetime object or list of datetime objects
        n: size of universe
    Returns:
        1xN series if single date, or len(date)xN dataframe if list
    """
    is_list = isinstance(dates, (tuple, list, np.ndarray, pd.Series))
    if is_list:
        dates = pd.to_datetime(dates).sort_values().tolist()
        dates_pad = pd.Series(
            [dates[0] + datetime.timedelta(days=i) for i in range(1, 21)]
            + dates
        ).sort_values()
        marketcap = get_fundamental_filled(
            None,
            dates[0] - datetime.timedelta(days=20),
            dates[-1],
            ['marketcap'],
            dates=dates_pad,
        )['marketcap']

        output = pd.DataFrame(index=dates, columns=range(1, n + 1))
        for date in dates:
            output.loc[date] = pd.Series(
                marketcap.loc[date].nlargest(n).index
            ).tolist()
    else:
        marketcap = get_fundamental_data_day(None, dates, ['marketcap'])
        marketcap.index = marketcap['ticker']
        marketcap = marketcap['marketcap']
        output = pd.Series(marketcap.nlargest(n).index)
    return output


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
