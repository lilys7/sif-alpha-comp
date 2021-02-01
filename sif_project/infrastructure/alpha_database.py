import psycopg2
import pickle
import os
import pandas as pd
import datetime

import sif_project.siftools.sif_utils as sif


# List of all columns currently in alpha table
alpha_cols = ['alpha', 'submission_date', 'sample_start', 'sample_end', 'oos_start', 'researcher', 'description'] # + ['results_id']

def write_alpha_db(**kwargs):
    '''
    Sends an alpha to the database.
    Keyword arguments:
    alpha - Name of alpha (string)
    sample_start - Start of in-sample data for alpha (date object)
    sample_end - End of in-sample data for alpha (date object)
    oos_start - Start of out-of-sample data for alpha (date object)
    researcher - Name of researcher submitting alpha (string)
    description - Description of how alpha functions (string)

    :returns:
    id - The ID of the alpha in the database (int)
    '''

    # Prepare columns and values to be passed into query

    # Specify all columns to be inserted into row
    alpha_query_cols = [arg for arg in alpha_cols if arg in kwargs.keys()]

    # Values to be inserted into columns for row
    alpha_query_vals = tuple([kwargs[arg] for arg in alpha_query_cols])

    # Flags to insert into query
    alpha_query_flags = ['%s' for _ in alpha_query_cols]

    # INSERT INTO alpha (col1, col2, ... colN) VALUES (%s, %s, ... %s) returning id;
    query = f"""INSERT INTO alpha ({", ".join(alpha_query_cols)}) VALUES ({", ".join(alpha_query_flags)}) returning id;"""
    _, results = execute_query(query, alpha_query_vals)
    alpha_id = results[0][0]

    return alpha_id


def read_alpha_db(search_params, requested_columns=None):
    """
    Reads alphas from the database using parameters specified by search_params,
    returns list of all alphas found.
    :params:
        search_params - Dictionary with keys as the columns to search on
        and values as the values to search using the columns.
        requested_columns - columns to return data for. If left None, returns all columns
    :returns:

    """
    results = None
    with psycopg2.connect(**CONNECTION_PARAMS) as conn:
        cur = conn.cursor()


        # has_sample_start = ['sample_start' in search_params.keys()]
        # has_sample_end = ['sample_end' in search_params.keys()]

        # Get all columns for WHERE clause search
        search_columns = [key for key in search_params.keys() if key not in ['sample_start', 'sample_end']]
        column_strings = [f"{col} = %s" for col in search_columns]

        # Join columns to form WHERE col1 = %s AND col2 = %s...
        search_col_string = " AND ".join(column_strings)

        # Values to use for search
        search_col_vals = tuple(search_params.values())

        # if has_sample_start and has_sample_end:
        #     search_col_string += " AND sample_start"

        if requested_columns == None:
            requested_columns = alpha_cols
    
        requested_cols_string = ", ".join(requested_columns)

        # SELECT col1, col2, ... colN FROM alpha WHERE search1=searchval1 AND search2=searchval2...;
        query = f"""
            SELECT {requested_cols_string}
            FROM alpha
            WHERE {search_col_string};
        """
        cur.execute(query, search_col_vals)
        results = cur.fetchall()

    return results

def write_returns_to_db(returns_file: str, alpha_id: int, is_pickle: bool=False):
    """
    Writes returns to database given dataframe or pickle file containing dataframe of daily returns
    :params:
        returns_file - Path to file containing returns output of alpha
        alpha_id - id of alpha in database of which returns are being analyzed
        is_pickle - If true, file path is to pickle file. Otherwise it is to a csv
    :returns:

    """

    df = None
    if is_pickle:
        f = open(returns_file, "rb")
        df = pd.DataFrame(pickle.load(f))
        f.close()
    else:
        df = pd.read_csv(returns_file)
    
    if not df:
    print("Error reading dataframe")
    return

    df.columns = ['returns']
    df['date'] = df.index
    df['alpha_id'] = alpha_id
    conn = psycopg2.connect(**CONNECTION_PARAMS)
    cur = conn.cursor()
    write_data(df, "returns", cur=cur, conn=conn)

def write_holdings_to_db(holdings_file: str, alpha_id: int, is_pickle: bool=False):
    """
    Writes holdings to database given dataframe or pickle file containing dataframe of daily holdings
    :params:
        holdings_file - Path to file containing holdings output of alpha
        alpha_id - id of alpha in database of which holdings are being analyzed
        is_pickle - If true, file path is to pickle file. Otherwise it is to a csv
    :returns:

    """
    df = None
    if is_pickle:
        f = open(holdings_file, "rb")
        df = pd.DataFrame(pickle.load(f))
        f.close()
    else:
        df = pd.read_csv(holdings_file)

    if not df:
        print("Error reading dataframe")
        return

    df['date'] = df.index
    df = df.melt(id_vars=['date'])
    df['alpha_id'] = alpha_id
    df.columns = ['date', 'ticker', 'weight', 'alpha_id']
    conn = psycopg2.connect(**CONNECTION_PARAMS)
    cur = conn.cursor()
    write_data(df, "holdings", cur=cur, conn=conn)

def read_returns_alpha(alpha_id: int, date_start:datetime.date=None, date_end:datetime.date=None):
    """
    Reads returns from alpha database for given alpha id
    :params:
       alpha_id - id of alpha in database with desired returns
       date_start - start date of desired returns
       date_end - end date of desired returns
    :returns:
    Dataframe containing returns for desired alpha, blank if alpha returns not in database
    """
    query = "SELECT * FROM returns WHERE alpha_id=%s {};"
    and_clause = ""
    where_params = [alpha_id]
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
    result = execute_query(query, where_params)
    return result

def read_holdings_alpha(alpha_id: int, ticker:str=None, date_start:datetime.date=None, date_end:datetime.date=None):
    """
    Reads holdings from alpha database given alpha id
    :params:
       alpha_id - id of alpha in database with desired holdings
       ticker - ticker for desired goldings
       date_start - start date of desired holdings
       date_end - end date of desired holdings
    :returns:
    Dataframe containing holdings for desired alpha, blank if alpha holdings not in database
    """
    query = "SELECT * FROM holdings WHERE alpha_id = %s {};"
    and_clause = ""
    where_params = [alpha_id]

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
    result = execute_query(query, where_params)
    return result


if __name__ == "__main__":
    date_start = datetime.date(2017, 1, 1)
    date_end = datetime.date(2017, 9, 1)
    read_holdings_alpha(1, ticker='ACGL')
    print(write_alpha_db(researcher="Jungus Bill"))
