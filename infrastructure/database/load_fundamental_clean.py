"""Cleans fundamental data, calculates ratios, and stores them in fundamental_clean"""
import sif_utils as su
import pandas as pd
import numpy as np

TABLE_NAME = 'fundamental_clean'
"""The dimension we're calculating factors from.
See https://www.quandl.com/databases/SF1/documentation?anchor=dimensions"""
DIMENSION = 'ARQ'


def calculate_factors(data: pd.DataFrame) -> pd.DataFrame:
    """
    Calculates all factors from the given data
    Args:
        data: DataFrame for the day with fundamental data keyed by ticker

    Returns: DataFrame containing factors keyed by ticker
    """
    factors = pd.DataFrame()
    factors[:]['ebt'] = data[:]['taxexp'] + data[:]['netinc']
    return factors

def testing():
    query = "SELECT * FROM fundamental_raw" \
            f" WHERE dimension='{DIMENSION}'" \
            f" AND ticker='MSFT'"
    cols, response = su.execute_query(query)

    print(cols)
    print(response)
