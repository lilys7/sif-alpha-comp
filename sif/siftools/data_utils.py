from typing import List, Set, Tuple, Union

import numpy as np
import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch

from sif.configs.db_config import CONNECTION_PARAMS

array_1d = Union[Set, List, Tuple, pd.Series, np.ndarray]


def execute_query(
        query: str, params: array_1d = None, commit: bool = False, many: bool = False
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
        many: Whether to use executemany when executing the query with params

    Returns:
        A tuple pair consisting of a list of column names and the results of
        the query. The results are a list of tuples, each corresponding to a
        table row. If the request fails or does not return a value, returns
        tuple of empty lists
    """

    col_names = None
    results = None
    with psycopg2.connect(**CONNECTION_PARAMS) as conn:
        cur = conn.cursor()
        # Execute query
        if many:
            execute_batch(cur, query, params)
        else:
            cur.execute(query, params)

        # Check for null response
        if cur.description is None:
            if not commit:
                raise ValueError(
                    "The query returned no data and the commit flag was not enabled. Are you sure this was a valid"
                    " query? Did you mean to commit these changes?"
                )
            return [], []

        # Get column names from response
        col_names = [desc.name for desc in cur.description]
        results = cur.fetchall()  # Get queried data

        if commit:
            conn.commit()
        cur.close()

    if results is None:
        if not commit:
            raise ValueError(
                "The query returned no data and the commit flag was not enabled. Are you sure this was a valid"
                " query? Did you mean to commit these changes?"
            )
        return [], []
    else:
        return col_names, results


def write_data(df: pd.DataFrame, table_name: str):
    """Writes dataframe into table

    Args:
        df: dataframe to be written into table
        table_name: name of desired table
    """
    # Write each row to database
    rows = list(df.itertuples(index=False))
    for row in rows:
        # Create list of names of columns that don't have null values
        columns = [field for field in row._fields if not pd.isnull(getattr(row, field))]

        # Drop null values from row by only selecting from columns without null vals
        row_drop_null = tuple(getattr(row, column) for column in columns)

        # Set flags for row objects and column names to be passed into SQL query
        columns_str = ", ".join(columns)
        sub_str = "%s," * len(row_drop_null)
        sub_str = sub_str[:-1]

        # Execute SQL query
        query = f"INSERT INTO {table_name} ({columns_str}) VALUES ({sub_str});"
        execute_query(query, row_drop_null, commit=True)
