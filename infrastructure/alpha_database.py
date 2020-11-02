import psycopg2

CONNECTION_PARAMS = {
    'database': 'sif_infra',
    'user': 'backtesting',
    'password': 'SIF_Research_Backtesting',
    'host': '142.93.116.14',
    'port': '5431',
}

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
    with psycopg2.connect(**CONNECTION_PARAMS) as conn:
        cur = conn.cursor()

        # Prepare columns and values to be passed into query

        # Specify all columns to be inserted into row
        alpha_query_cols = [arg for arg in alpha_cols if arg in kwargs.keys()]

        # Values to be inserted into columns for row
        alpha_query_vals = tuple([kwargs[arg] for arg in alpha_query_cols])

        # Flags to insert into query
        alpha_query_flags = ['%s' for _ in alpha_query_cols]

        # INSERT INTO alpha (col1, col2, ... colN) VALUES (%s, %s, ... %s) returning id;
        query = f"""INSERT INTO alpha ({", ".join(alpha_query_cols)}) VALUES ({", ".join(alpha_query_flags)}) returning id;"""
        cur.execute(query, alpha_query_vals)
        alpha_id = cur.fetchone()[0]

        conn.commit()
        cur.close()

        return alpha_id

def read_alpha_db(search_params, requested_columns=None):
    """
    Reads alphas from the database using parameters specified by search_params,
    returns list of all alphas found.
    :params:
    search_params - Dictionary with keys as the columns to search on
    and values as the values to search using the columns.
    requested_columns - columns to return data for. If left None, returns all columns
    """
    results = None
    with psycopg2.connect(**CONNECTION_PARAMS) as conn:
        cur = conn.cursor()

        # Get all columns for WHERE clause search
        search_columns = search_params.keys()
        column_strings = [f"{col} = %s" for col in search_columns]

        # Join columns to form WHERE col1 = %s AND col2 = %s...
        search_col_string = " AND ".join(column_strings)

        # Values to use for search
        search_col_vals = tuple([search_params[col] for col in search_columns])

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