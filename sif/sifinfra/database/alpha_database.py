# Standard libs
import datetime
import os

import pandas as pd
# External libs
import psycopg2

# Internal libs
import sif.sifinfra.sif_utils as su
from sif.configs.db_config import CONNECTION_PARAMS

# List of all columns currently in alpha table
alpha_cols = ['name', 'submission_date', 'sample_start', 'sample_end',
              'oos_start', 'researcher', 'description']


def alpha_id_from_name(name):
    """Gets alpha_id associated with an alpha name

    Args:
        name: (str) name of the alpha

    Returns: (int) alpha_id associated with the given name
    """
    resp = read_alpha_db({'name': name}, ['id'])
    if len(resp) == 0:
        return None
    return resp[0][0]


def write_alpha_db(**kwargs):
    """Sends an alpha to the database.

    Keyword arguments:
        name - Name of alpha (string)
        submission_date - Date of alpha submission (date object)
        sample_start - Start of in-sample data for alpha (date object)
        sample_end - End of in-sample data for alpha (date object)
        oos_start - Start of out-of-sample data for alpha (date object)
        researcher - Name of researcher submitting alpha (string)
        description - Description of how alpha functions (string)

    Returns:
        id - The ID of the alpha in the database (int)
    """

    # Prepare columns and values to be passed into query

    # Specify all columns to be inserted into row
    alpha_query_cols = [arg for arg in alpha_cols if arg in kwargs.keys()]

    # Values to be inserted into columns for row
    alpha_query_vals = tuple([kwargs[arg] for arg in alpha_query_cols])

    # Flags to insert into query
    alpha_query_flags = ['%s' for _ in alpha_query_cols]

    # INSERT INTO alpha (col1, col2, ... colN)
    # VALUES (%s, %s, ... %s) returning id;
    query = f"""INSERT INTO alpha ({", ".join(alpha_query_cols)})
    VALUES ({", ".join(alpha_query_flags)}) returning id;"""
    _, results = su.execute_query(query, alpha_query_vals)
    alpha_id = results[0][0]

    return alpha_id


def read_alpha_db(search_params, requested_columns=None):
    """Reads alphas from the database using parameters specified by search_params,
    returns list of all alphas found.
    Args:
        search_params - Dictionary with keys as the columns to search on
        and values as the values to search using the columns.
        requested_columns - columns to return data for.
        If left None, returns all columns
    Returns:

    """
    results = None
    with psycopg2.connect(**CONNECTION_PARAMS) as conn:
        cur = conn.cursor()

        # Get all columns for WHERE clause search
        search_columns = [key for key in search_params.keys() if key not in
                          ['sample_start', 'sample_end']]
        column_strings = [f"{col} = %s" for col in search_columns]

        # Join columns to form WHERE col1 = %s AND col2 = %s...
        search_col_string = " AND ".join(column_strings)

        # Values to use for search
        search_col_vals = tuple(search_params.values())

        # if has_sample_start and has_sample_end:
        #     search_col_string += " AND sample_start"

        if requested_columns is None:
            requested_columns = alpha_cols

        requested_cols_string = ", ".join(requested_columns)

        # SELECT col1, col2, ... colN FROM alpha
        # WHERE search1=searchval1 AND search2=searchval2...;
        query = f"""
            SELECT {requested_cols_string}
            FROM alpha
            WHERE {search_col_string};
        """
        cur.execute(query, search_col_vals)
        results = cur.fetchall()

    return results


def write_returns_to_db(returns_file: str, alpha_id: int):
    """Writes returns to database given dataframe or pickle file containing
    dataframe of daily returns
    Args:
        returns_file - Path to file containing returns output of alpha
        alpha_id - id of alpha in database of which returns are being analyzed
    Returns:

    """

    df = None
    _, filetype = os.path.splitext(returns_file)
    # Read in dataframe from file and format columns
    if filetype == ".pkl":
        df = pd.DataFrame(pd.read_pickle(returns_file))
        if df is None:
            print("Error reading dataframe from file")
            return
        df['date'] = df.index
        df.columns = ['returns', 'date']
    else:
        df = pd.read_csv(returns_file)
        if df is None:
            print("Error reading dataframe from file")
            return
        df.columns = ['date', 'returns']
    write_returns_df(df, alpha_id)


def write_returns_df(returns_df, alpha_id):
    """Writes returns dataframe to alpha_returns table. DataFrame indexed

    Args:
        returns_df: DataFrame with column names 'date' and 'returns'
        alpha_id: id of alpha that produced returns_df

    Returns:
    """
    # Write dataframe to database
    returns_df['alpha_id'] = alpha_id
    conn = psycopg2.connect(**CONNECTION_PARAMS)
    cur = conn.cursor()
    su.write_data(returns_df, "alpha_returns", cur=cur, conn=conn)


def write_holdings_to_db(holdings_file: str, alpha_id: int):
    """Writes holdings to database given dataframe or
    pickle file containing dataframe of daily holdings

    Args:
        holdings_file - Path to file containing holdings output of alpha
        alpha_id - id of alpha in database of which holdings are being analyzed
    Returns:
    """
    # Read in dataframe from file
    df = None
    _, filetype = os.path.splitext(holdings_file)
    if filetype == ".pkl":
        df = pd.DataFrame(pd.read_pickle(holdings_file))
        if df is None:
            print("Error reading dataframe from file")
            return

        df['date'] = df.index
    else:
        df = pd.read_csv(holdings_file, index_col=0)

        if df is None:
            print("Error reading dataframe from file")
            return
        print(df)
    write_holdings_df(df, alpha_id)


def write_holdings_df(holdings_df, alpha_id):
    """Writes holdings DataFrame to alpha_returns table. DataFrame must have a date column!

    Args:
        holdings_df: DataFrame with holdings with columns as tickers and date
        alpha_id: ID of alpha that produced the holdings

    Returns:
    """
    # Melt dataframe to get it in in correct format of
    # row = (date, ticker, weight, returns)
    holdings_df = holdings_df.melt(id_vars=['date'])
    holdings_df.columns = ['date', 'ticker', 'weight']

    # Add alpha ID columns
    holdings_df['alpha_id'] = alpha_id
    conn = psycopg2.connect(**CONNECTION_PARAMS)
    cur = conn.cursor()

    # Write to database
    su.write_data(holdings_df, "alpha_holdings", cur=cur, conn=conn)


def read_returns_alpha(alpha_id: int, date_start: datetime.date = None,
                       date_end: datetime.date = None):
    """Reads returns from alpha database for given alpha id
    Args:
       alpha_id - id of alpha in database with desired returns
       date_start - start date of desired returns
       date_end - end date of desired returns
    Returns:
        List of tuples containing returns for desired alpha, blank if alpha
        returns not in database
    """
    query = "SELECT * FROM alpha_returns WHERE alpha_id=%s {};"
    and_clause = ""
    where_params = [alpha_id]

    # Add correct search parameters for date range
    if date_start and date_end:
        and_clause = "AND date BETWEEN %s AND %s"
        where_params.extend([date_start, date_end])
    elif date_start:
        and_clause = "AND date >= %s"
        where_params.append(date_start)
    elif date_end:
        and_clause = "AND date <= %s"
        where_params.append(date_end)

    query = query.format(and_clause)
    result = su.execute_query(query, where_params)
    return result


def read_holdings_alpha(alpha_id: int, ticker: str = None, date_start:
                        datetime.date = None, date_end: datetime.date = None):
    """Reads holdings from alpha database given alpha id
    Args:
       alpha_id - id of alpha in database with desired holdings
       ticker - ticker for desired goldings
       date_start - start date of desired holdings
       date_end - end date of desired holdings
    Returns:
        List of tuples containing holdings for desired alpha,
        blank if alpha holdings not in database
    """
    query = "SELECT * FROM alpha_holdings WHERE alpha_id = %s {};"
    and_clause = ""
    where_params = [alpha_id]

    # Add correct search parameters for date range
    if date_start and date_end:
        and_clause = "AND date BETWEEN %s AND %s "
        where_params.extend([date_start, date_end])
    elif date_start:
        and_clause = "AND date >= %s "
        where_params.append(date_start)
    elif date_end:
        and_clause = "AND date <= %s "
        where_params.append(date_end)

    if ticker:
        and_clause += "AND ticker = %s"
        where_params.append(ticker)

    query = query.format(and_clause)
    result = su.execute_query(query, where_params)
    return result


if __name__ == "__main__":
    pass
