"""This module serves as an full API for the abstract feature pool database. It also implements necessary functionality
to add new features to the database and other helper utilities for building features and pulling data easily."""
import datetime
from enum import Enum
from functools import reduce
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple, Union

import numpy as np
import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch

from sif.configs.config import DataStruct, Date, Key
from sif.configs.db_config import (CONNECTION_PARAMS, DATE_COL, DATE_INFO,
                                   FEATURE_TABLE, FR, FR_TABLE, PERMA_INFO,
                                   PERMATICKER_COL, SER, SER_TABLE, TABLE_META,
                                   TI, TI_TABLE, TYPES)

array_1d = Union[Set, List, Tuple, pd.Series, np.ndarray]
TYPE_MAP = {
    int: 'INT',
    str: 'VARCHAR(255)',
    bool: 'BOOL',
    float: 'FLOAT(8)',
    datetime.date: 'DATE',
    datetime.datetime: 'TIMESTAMP'
}


class DataType(Enum):
    """Defines the types for each data table making it easy to access properties of these tables"""
    TICKER = TI, TI_TABLE, (PERMATICKER_COL,)
    SERIES = SER, SER_TABLE, (DATE_COL,)
    FRAME = FR, FR_TABLE, (PERMATICKER_COL, DATE_COL)

    def __new__(cls, *args, **kwargs):
        # Set the first value as the value property
        obj = object.__new__(cls)
        obj._value_ = args[0]
        return obj

    def __init__(self, _: str, table: str, primary_keys: Tuple[str]):
        # Skip the first arg (value), and set remaining properties (table, primary_key)
        self._table_ = table
        self._primary_keys_ = primary_keys

    @property
    def table(self):
        return self._table_

    @property
    def primary_keys(self):
        return self._primary_keys_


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


def write_data(df: pd.DataFrame, table_name: str, conn, cur):
    """Writes dataframe into table

    Args:
        df: dataframe to be written into table
        table_name: name of desired table
        cur: pyodbc cursor to be used. If none, temporary connection is used
        conn: pyodbc connection to be used
              If none, temporary connection will be used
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
        cur.execute(query, row_drop_null)

    # close connection
    conn.commit()
    cur.close()
    conn.close()


from sif.sifinfra.logging import logging  # noqa: E402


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
        attr_df = df[[PERMATICKER_COL, attr]].pivot(columns=PERMATICKER_COL, values=attr)
        df_dict[attr] = attr_df.reindex(
            sorted(attr_df.columns), axis=1
        )  # sort by columns by ticker symbol
    return df_dict


def get_trading_days(
        start_date: Optional[Date] = None, end_date: Optional[Date] = None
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
    query = f"SELECT {DATE_COL} FROM {DataType.SERIES.table}"
    date_conds = []
    query_params = []

    if start_date:
        date_conds.append(f"{DATE_COL} >= %s")
        query_params.append(start_date)
    if end_date:
        date_conds.append(f"{DATE_COL} <= %s")
        query_params.append(end_date)
    date_query = " AND ".join(date_conds)

    # Add WHERE clause to specify date range
    if date_query:
        query += f" WHERE {date_query} AND is_trading = %s"
    else:
        query += " WHERE is_trading = %s"
    query_params.append(True)
    cols, response = execute_query(query, query_params)

    # Get dates from response and convert to datetime
    dates = pd.to_datetime(sorted([item[0] for item in response]))
    return dates


def trading_days_to_date(
        date: Date, n: int, lookback: bool = True
) -> Date:
    """Calculates the date that is N trading days from the given date

    Args:
        date: Initial date to compare to
        n: number of trading days away from the given date
        lookback: whether to return forward looking, or backward looking date
    """
    if lookback:
        dates = get_trading_days(date - datetime.timedelta(days=n * 2), date)
        dates = dates[dates < date]
    else:
        dates = get_trading_days(date, date + datetime.timedelta(days=n * 2))
        dates = dates[dates > date]

    if dates.shape[0] < n:
        raise Exception(f"{n} days is out of range for this dataset.")

    dates = dates.sort_values().to_list()
    # If lookback, grab date from end, otherwise grab it from beginning
    return dates[-n] if lookback else dates[n - 1]


def dates_to_trading_days(
        start_date: Optional[Date] = None, end_date: Optional[Date] = None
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


def date_is_trading(date: Date) -> bool:
    """Converts date to is_trading boolean

    Args:
        date: Date to check if trading day

    Returns:
        True if day is trading day, False is not

    Raises:
        KeyError: Date is not in the database
    """
    query = f"SELECT is_trading FROM {SER_TABLE} WHERE {DATE_COL} = %s"
    cols, result = execute_query(query, (date,))
    if result:
        return result[0][0]
    raise KeyError(f"Date: {date} not found in {SER_TABLE} index")


def get_features_info(
        features: Iterable[str] = (),
        tables: Iterable[str] = (),
        data_types: Iterable[str] = (),
        cols: Iterable[str] = ('feature', 'table_name', 'data_type')
):
    """Comprehensive api for features metadata table

    Args:
        features: Optionally provide a list of features to filter on
        tables: Optionally provide a list of tables to filter on
        data_types: Optionally provide a list of data types to filter on
        cols: Iterable of columns to select from feature metadata. By default the api will return:
              (feature, table, data_type) columns

    Returns:
        DataFrame of data pulled from features metadata table
    """
    query = f"SELECT {', '.join(cols)} FROM {FEATURE_TABLE}"
    # Construct WHERE conditions as necessary
    features_query = f"feature IN ({', '.join('%s' for _ in features)})" if features else ''
    tables_query = f"table_name IN ({', '.join('%s' for _ in tables)})" if tables else ''
    types_query = f"data_type IN ({', '.join('%s' for _ in data_types)})" if data_types else ''

    # Select the WHERE conditions that are used
    temp = [q for q in (features_query, tables_query, types_query) if q != '']
    if temp:
        query += f" WHERE {' AND '.join(temp)}"
    # Add parameters in the same order as the query construction
    params = tuple(list(features) + list(tables) + list(data_types))

    columns, results = execute_query(query, params)
    data = pd.DataFrame(results, columns=columns)
    return data


def get_table_info(
        tables: Iterable[str] = (),
        data_types: Iterable[DataType] = (),
        cols: Iterable[str] = ('table_name', 'data_type', 'date_col', 'permaticker_col')
) -> pd.DataFrame:
    """Comprehensive api for tables metadata table

    Args:
        tables: Optionally provide a list of tables to filter on
        data_types: Optionally provide a list of data types to filter on
        cols: Iterable of columns to select from tables metadata. By default the api will return:
              (table_name, data_type, date_col, permaticker_col) columns

    Returns:
        DataFrame of data pulled from features metadata table
    """
    query = f"SELECT {','.join(cols)} FROM {TABLE_META}"
    # Construct WHERE conditions as necessary
    tables_query = f"table_name IN ({', '.join('%s' for _ in tables)})" if tables else ''
    types_query = f"data_type IN ({', '.join('%s' for _ in data_types)})" if data_types else ''

    # Select the WHERE conditions that are used
    temp = [q for q in (tables_query, types_query) if q != '']
    if temp:
        query += f" WHERE {' AND '.join(temp)}"
    # Add parameters in the same order as the query construction
    params = tuple(list(tables) + list(data_types))

    columns, results = execute_query(query, params)
    data = pd.DataFrame(results, columns=columns)
    return data


def get_existing_features(features: Iterable[str]) -> Tuple[str]:
    """Checks database schema for currently used features

    Args:
          features: Iterable of feature names to check for in database

    Returns:
          A tuple of feature names that were provided and already exist in the database
    """
    query = f"SELECT feature FROM {FEATURE_TABLE}"
    _, cols = execute_query(query)
    existing_columns = set([i[0] for i in cols])
    return tuple(existing_columns & set(features))


def create_db_columns(
        data_type: DataType, feature_names: Iterable[str], feature_types: Iterable[Union[type, str]]
) -> bool:
    """Creates columns for the given feature names if possible and adds them to feature_meta table.

    Args:
        data_type: data type of the given features, corresponding to the data table
        feature_names: Iterable of feature names to create columns for
        feature_types: Iterable of corresponding postgresql feature types for each feature name

    Returns:
        True if columns were created successfully, errors if failed
    """
    logging.info(
        f"Attempting to create new columns for datatype: {data_type} for the features: {feature_names}"
        f" with types: {feature_types}", source=5
    )
    # Check feature names are available in main DB schema
    if len(_unavail_names := get_existing_features(feature_names)):
        raise AttributeError(
            f"Cannot add columns to database, the following feature names already exist: {_unavail_names}"
        )

    def _type_to_str(type_):
        if isinstance(type_, str):
            return type_
        elif isinstance(type_, type):
            if type_ in TYPE_MAP:
                return TYPE_MAP[type_]
            else:
                raise AttributeError(
                    f"Unsupported python type: {type_} does not have default SQL value, please provide string"
                )
        else:
            raise AttributeError(
                f"Unexpected feature type encountered, unexpected string of SQL type or python type, got: {type(type_)}"
            )

    query = f"ALTER TABLE {data_type.table}"
    meta_params = []
    for n, t in zip(feature_names, feature_types):
        query += f"\n ADD COLUMN {n} {_type_to_str(t)},"
        meta_params.append((n, data_type.table, data_type.value))
    query = query[:-1]
    query += ";"
    # print(f"create_columns: {query} params=[], commit=True")
    execute_query(query, [], commit=True)  # Add columns
    logging.info(f"Successfully added features: {feature_names} to table: {data_type.table}", source=5)

    # Add features to feature_meta table
    logging.info("Updating feature meta table with newly inserted features", source=5)
    meta_query = f"INSERT INTO {FEATURE_TABLE}(feature, table_name, data_type) VALUES(%s, %s, %s)"
    execute_query(meta_query, meta_params, commit=True, many=True)
    logging.info(f"Successfully added feature metadata for the new features: {feature_names}")
    return True


def get_data_type_keys(data_type: DataType) -> Set[Key]:
    """Gets a set of primary keys in the data type's respective data table

    Args:
        data_type: data type to specify which table

    Returns:
        Set of primary keys from that table
    """
    query = f"SELECT {', '.join(data_type.primary_keys)} FROM {data_type.table}"
    cols, results = execute_query(query)  # Get table primary keys

    # Unpack results in to a set of keys for the respective table
    if data_type == DataType.TICKER or data_type == DataType.SERIES:
        return set(row[0] for row in results)
    elif data_type == DataType.FRAME:
        return set(tuple(row) for row in results)
    return set()


TI_ADD_KEYS = Iterable[Dict[str, Any]]
SER_ADD_KEYS = Dict[Date, Dict[str, Any]]
FR_ADD_KEYS = Tuple[TI_ADD_KEYS, SER_ADD_KEYS]


def _validate_permaticker_keys(add_keys: TI_ADD_KEYS):
    """Checks provided keys contain the required metadata information for permaticker entries and do not interfere with
     current permatickers.

    Args:
        add_keys: Iterable of date keys to check validity of

    Raises:
        ValueError if the provided add_keys information is not a valid structure
        KeyError if the provided add_keys are already taken in the database
    """
    # Check data structure is correct
    set_perma_info = set(PERMA_INFO)
    if any(not isinstance(key, dict) or set_perma_info - set(key.keys()) for key in add_keys):
        raise ValueError(
            f"Keys for the {DataType.TICKER.table} table must all be dictionaries providing the following metadata "
            f"information: {PERMA_INFO}. Missing one or more keys in the meta dict(s)."
        )

    def _overlapping_permas(info):
        """Helper function to check metadata does not interfere with current permatickers"""
        # Query all permatickers with matching ticker and exchange that has an overlapping start/end date
        query = f"""SELECT {PERMATICKER_COL} FROM {DataType.TICKER.table}
         WHERE ticker = %s AND exchange = %s AND NOT (first_date > %s OR last_date < %s)"""
        params = (info['ticker'], info['exchange'], info['last_date'], info['first_date'])
        cols, results = execute_query(query, params)
        return [row[0] for row in results]

    # Check metadata is consistent with current and new keys
    add_keys = list(add_keys)
    for i, perma in enumerate(add_keys, 1):
        for o_perma in add_keys[i:]:
            if (
                    perma['ticker'] == o_perma['ticker'] and perma['exchange'] == o_perma['exchange'] and
                    not (o_perma['first_date'] > perma['last_date'] or o_perma['last_date'] < perma['first_date'])
            ):
                raise KeyError(
                    f"Additional keys contain conflicting information within the new keys given: {perma} and {o_perma}"
                )

    if any(_overlapping_permas(info) for info in add_keys):
        raise KeyError(
            "One or more of the metadata dicts provided have a conflict with currently existing permatickers"
        )


def _valdate_date_keys(add_keys: SER_ADD_KEYS):
    """Checks provided keys are valid date keys and are not already used in the database

        Args:
            add_keys: Iterable of date keys to check validity of

        Raises:
            ValueError if the provided add_keys information is not a valid structure
            KeyError if the provided add_keys are already taken in the database
    """
    # Check data structure is correct
    if not isinstance(add_keys, dict) or not all(isinstance(meta, dict) for meta in add_keys.values()):
        raise ValueError(
            f"add_keys for the {DataType.SERIES.table} must be provided as a dictionary of dates whose values are "
            f"dictionaries with metadata for the date, got: {type(add_keys)}"
        )
    set_date_info = set(DATE_INFO)
    if any(set_date_info - set(key.keys()) for key in add_keys.values()):
        raise ValueError(
            f"add_keys for the {DataType.SERIES.table} table must all be dictionaries providing the following metadata"
            f" information: {DATE_INFO}. Missing one or more keys in the meta dicts(s)."
        )

    # Check metadata is consistent with current and new keys
    curr_dates = get_data_type_keys(DataType.SERIES)
    if _taken_dates := set(curr_dates) & set(add_keys.keys()):
        raise KeyError(f"The following dates already exist in the {DataType.SERIES.table} table: {_taken_dates}")


def _insert_frame_keys(frame_keys: List[Tuple[int, Date]]) -> Tuple:
    """Helper function to insert new primary keys into the frame data table

    Args:
        frame_keys: List of tuples representing new (permaticker, date) primary key for the frame data table
    """
    logging.info(f"Inserting {len(frame_keys)} new frame primary keys", source=5)
    row_query = f"({', '.join(['%s' for _ in DataType.FRAME.primary_keys])})"
    query = f"""INSERT INTO {DataType.FRAME.table}({', '.join(DataType.FRAME.primary_keys)})
     VALUES {', '.join([row_query for _ in frame_keys])}
     RETURNING {PERMATICKER_COL}, {DATE_COL}
     """
    return execute_query(query, frame_keys, commit=True)


def insert_permaticker_keys(add_keys: Iterable[Dict[str, Any]], validate: bool = True,
                            return_frame_keys: bool = False) -> List[Key]:
    """Inserts new permatickers into the database, optionally checks the add_keys provided are valid.

    Args:
        add_keys: Iterable of permaticker metadata to insert into database.
        validate: Boolean flag, whether or not to validate add_keys before attempting to insert them.
        return_frame_keys: If True, return the frame keys added, otherwise returns just the permatickers.

    Raises:
        ValueError if the provided add_keys information is not a valid structure
        KeyError if the provided add_keys are already taken in the database

    Returns:
        List of newly made permatickers if the keys were inserted successfully
    """
    if validate:
        _validate_permaticker_keys(add_keys)
    logging.info(f"Inserting {len(list(add_keys))} new frame primary keys", source=5)

    # Insert keys
    row_query = f"({', '.join('%s' for _ in PERMA_INFO)})"
    meta_cols_query = ', '.join(PERMA_INFO)
    query = f"""INSERT INTO {DataType.TICKER.table}({meta_cols_query})
     VALUES {', '.join([row_query for _ in add_keys])} RETURNING {PERMATICKER_COL}
     """
    # Get params in the same order as column insertion
    params = [
        tuple(info[meta] for meta in PERMA_INFO)
        for info in add_keys
    ]
    cols, results = execute_query(query, params, commit=True)
    new_permas = [row[0] for row in results]

    # Add frame keys for each date for each new permaticker
    date_keys = get_data_type_keys(DataType.SERIES)
    frame_keys = [(perma, date) for perma in new_permas for date in date_keys]
    cols, response = _insert_frame_keys(frame_keys)
    if return_frame_keys:
        p = cols.index(PERMATICKER_COL)
        d = cols.index(DATE_COL)
        return [(row[p], row[d]) for row in response]
    else:
        return new_permas


def insert_date_keys(add_keys: Dict[Date, Dict[str, Any]], validate: bool = True, return_frame_keys: bool = False) \
        -> List[Key]:
    """Inserts new date keys into the database, optionally checks the add_keys provided are valid.

    Args:
        add_keys: Iterable of date keys to add to database
        validate: Boolean flag, whether or not to validate add_keys before attempting to insert them
        return_frame_keys: If True, return the frame keys added, otherwise returns just the dates.

    Raises:
        ValueError if the provided add_keys information is not a valid structure
        KeyError if the provided add_keys are already taken in the database

    Returns:
        List of inserted dates if keys were sucessfully inserted
    """
    if validate:
        _valdate_date_keys(add_keys)

    # Insert keys
    row_query = f"({', '.join('%s' for _ in DataType.SERIES.primary_keys + DATE_INFO)})"  # Build template for row
    meta_cols_query = ', '.join(DataType.SERIES.primary_keys + DATE_INFO)  # Columns we are inserting into
    query = f"""INSERT INTO {DataType.SERIES.table}({meta_cols_query})
     VALUES {', '.join([row_query for _ in add_keys.keys()])} RETURNING {DATE_COL}
     """
    # Get params in the same order as column insertion, including the date primary key first
    params = [
        tuple([date] + [info[meta] for meta in DATE_INFO])
        for date, info in add_keys.items()
    ]
    cols, results = execute_query(query, params, commit=True)
    new_dates = pd.to_datetime([row[0] for row in results]).tolist()

    # Add frame keys for each permaticker for each new date
    perma_keys = get_data_type_keys(DataType.TICKER)
    frame_keys = [(perma, date) for perma in perma_keys for date in new_dates]
    cols, response = _insert_frame_keys(frame_keys)
    if return_frame_keys:
        p = cols.index(PERMATICKER_COL)
        d = cols.index(DATE_COL)
        return [(row[p], row[d]) for row in response]
    else:
        return new_dates


def add_keys_to_db(add_keys: Union[TI_ADD_KEYS, SER_ADD_KEYS, FR_ADD_KEYS], data_type: DataType) -> List[Key]:
    """Attempt to add new primary keys to the given data type's data table

    Adding new primary keys always affects at least two tables, one being the frame table.
    Adding new permatickers affects the ticker and frame table
    Adding new dates affects the series and frame table
    Adding new (permaticker, date) keys affects all three tables

    Args:
        add_keys: Iterable of keys that are valid primary key entries for the specified data type
        data_type: data_type adding keys for

    Return:
        List of keys that were added.
    """
    # Check keys are valid for respective data type
    if data_type == DataType.TICKER:
        return insert_permaticker_keys(add_keys)
    elif data_type == DataType.SERIES:
        return insert_date_keys(add_keys)
    elif data_type == DataType.FRAME:
        if not isinstance(add_keys, tuple):
            raise ValueError(
                f"Keys for the {data_type.table} table must be a tuple of iterables,"
                f" containing permaticker add information and date add information respectively"
            )
        perma_keys, date_keys = add_keys
        logging.info(
            f"Adding new frame keys including {len(perma_keys)} permaticker keys and {len(date_keys)} date keys",
            source=5
        )

        # Validate both first because if one fails we just want to exit without modifying any tables
        _validate_permaticker_keys(perma_keys)
        _valdate_date_keys(date_keys)
        new_frames = set(insert_permaticker_keys(perma_keys, validate=False, return_frame_keys=True))
        new_frames = new_frames.union(insert_date_keys(date_keys, validate=False, return_frame_keys=True))
        return list(new_frames)
    else:
        raise AttributeError(f"Expected one of: [{', '.join(str(dt) for dt in DataType)}], got {data_type}")


def submit_feature(feature, skip_keys: Iterable[Key] = tuple(), add_keys: Iterable[Key] = None):
    logging.info(f"Attempting to add new features: {feature.names} from feature object: {feature.__class__}", source=5)
    # Create empty columns in respective table for features
    if not create_db_columns(feature.data_type, feature.names, feature.types):
        raise ValueError("Failed to create columns for features")
    logging.info(f"Successfully created new feature columns for feature objet: {feature.__class__}", source=5)

    # Get relevant keys from given data table and remove specified skip_keys, if any
    keys = get_data_type_keys(feature.data_type) - set(skip_keys)
    logging.info(
        f"Attempting to write data chunk for feature object: {feature.__class__} with features: {feature.names}"
        f" for {len(keys)} keys", source=5
    )
    if not feature.write_chunk(keys):
        raise ValueError("Failed to write data for features")
    logging.info(f"Successfully wrote data for feature object: {feature.__class__}")

    # If add_keys are given, attempt to populate the respective data tables with these new keys
    if add_keys is not None:
        logging.info(
            f"Attempting to add {len(list(add_keys))} new keys to the database for feature object: {feature.__class__}"
            f" with type: {feature.data_type}", source=5
        )
        new_keys = add_keys_to_db(add_keys, feature.data_type)
        logging.info(f"Successfully added {len(new_keys)} for feature object: {feature.__class__}")
        # Write data for additional keys
        logging.info(
            f"Attempting to write data chunk for newly added keys for: {feature.__class__}", source=5
        )
        if not feature.write_chunk(new_keys):
            raise ValueError("Failed while writing feature data for additional keys")
        logging.info(f"Successfully wrote data for feature object: {feature.__class__}")


def permaticker_to_ticker(permaticker: int) -> str:
    """Helper function to grab the ticker associated with a given permaticker

    Args:
        permaticker: Permaticker to find ticker for

    Raises:
        ValueError if matching permaticker not found

    Returns:
        Ticker associated with provided permaticker
    """
    query = f"SELECT ticker FROM {TI_TABLE} WHERE {PERMATICKER_COL} = %s"
    cols, results = execute_query(query, (permaticker,))
    if not results:
        raise ValueError(f"Permaticker not found matching: {permaticker}")
    return results[0][0]


def permatickers_to_tickers(permatickers: List[int]) -> Dict[int, str]:
    """Helper function to grab the tickers associated with a list of given permatickers

    Args:
        permatickers: List of ermatickers to find tickers for

    Raises:
        ValueError if one or more matching permatickers are not found

    Returns:
        Dictionary with keys of the permatickers passed in and values as the ticker associated with the permaticker
    """
    query = f"SELECT {PERMATICKER_COL}, ticker FROM {TI_TABLE}" \
            f" WHERE {PERMATICKER_COL} IN ({', '.join('%s' for _ in permatickers)})"
    cols, results = execute_query(query, permatickers)
    data = pd.DataFrame(results, columns=cols).set_index(PERMATICKER_COL)['ticker']

    if _missing_perma := set(permatickers) - set(data.index):
        raise ValueError(f"Failed to find information for the following permatickers: {_missing_perma}")
    return data.to_dict()


# Preload features and table metadata to speed up abstract searches
TABLE_INFO: Dict[str, Dict[str, Union[str, Set]]] = get_table_info().set_index('table_name').to_dict(orient='index')
FEATURES_INFO = get_features_info(cols=('feature', 'table_name', 'data_type'))
feat_info_groups = FEATURES_INFO.groupby('table_name')
for table in TABLE_INFO:
    if table in list(feat_info_groups.groups.keys()):
        TABLE_INFO[table]['features'] = set(feat_info_groups.get_group(table)['feature'])
    else:
        TABLE_INFO[table]['features'] = set()
ALL_FEATURES = set(FEATURES_INFO['feature'])
FEATURE_TYPES = FEATURES_INFO.set_index('feature').to_dict()['data_type']
del FEATURES_INFO, feat_info_groups


def get_table_features(features):
    """Helper utility to convert an iterable of features to a dictionary of table names whose values contain
    a set of the features available in that table. Each feature will appear in at most 1 table.
    """
    features = set(features)
    table_features = {}
    for table in TABLE_INFO:
        cols = features.intersection(TABLE_INFO[table]['features'])
        if cols:
            table_features[table] = cols
    return table_features


def _get_ticker_data(table_features, table, ticker_col, ticker_query, permatickers):
    """Helper function for pulling data from table of frame ticker type

    Used in get_data call, behavior is not supported from outside of it; should not be used indirectly!

    Args:
        table_features: Dictionary of table names and sets of features in them to pull
        table: Which table to pull from in this current call
        ticker_col: Permaticker column name of the current table
        ticker_query: IN query for permatickers
        permatickers: List of permatickers corresponding to ticker query

    Returns:
        Dictionary of series for each feature in table_features[table]
    """
    base_query = f"SELECT {','.join(table_features[table].union({ticker_col}))} FROM {table}"
    if ticker_query:
        query = f"{base_query} WHERE {ticker_query}"
        params = list(permatickers)
    else:
        query = base_query
        params = []
    cols, data = execute_query(query, params)

    # Format output into DataFrame and set index to permatickers
    data = pd.DataFrame(data, columns=cols)
    if data.duplicated(subset=[ticker_col]).any():
        raise ValueError(
            f"Data pulled from table: {table} including features: {table_features[table]} had duplicate rows"
            f" on the primary key index"
        )
    data = data.sort_values(ticker_col).set_index(ticker_col)

    # Convert to dictionary of features, {column: series}, and add to output
    data = data.to_dict(orient='series')
    return data


def _get_series_data(
        table_features: Dict[str, Set[str]],
        table: str,
        date_col: str,
        date_query: str,
        date_params: List[Date],
        trading_days: Optional[Set[Date]]
) -> Dict[str, pd.Series]:
    """Helper function for pulling data from table of frame series type

    Used in get_data call, behavior is not supported from outside of it; should not be used indirectly!

    Args:
        table_features: Dictionary of table names and sets of features in them to pull
        table: Which table to pull from in this current call
        date_col: Date column name of the current table
        date_query: BETWEEN query for start and end date, could be >= or <= if only one provided
        date_params: List of dates corresponding to date query
        trading_days: Optionally provide list of dates to filter on (trading days). If not None, rows will be dropped
                      where date_col is not in this set of dates

    Returns:
        Dictionary of series for each feature in table_features[table]
    """
    base_query = f"SELECT {','.join(table_features[table].union({date_col}))} FROM {table}"
    # If table does not use tickers, output will be dataframe where each column is a feature, index = dates
    if date_query:
        query = f"{base_query} WHERE {date_query}"
        params = date_params
    else:
        query = base_query
        params = []
    cols, data = execute_query(query, params)

    # Format output into DataFrame and set index to dates
    data = pd.DataFrame(data, columns=cols)
    if trading_days is not None:
        data = data[data[date_col].isin(trading_days)]
    if data.duplicated(subset=[date_col]).any():
        raise ValueError(
            f"Data pulled from table: {table} including features: {table_features[table]} had duplicate rows"
            f" on the primary key index"
        )
    data = data.sort_values(date_col).set_index(date_col)

    # Convert to dictionary of features, {column: series}, and add to output
    data = data.to_dict(orient='series')
    return data


def _get_frame_data(
        table_features: Dict[str, Set[str]],
        table: str,
        ticker_col: str,
        date_col: str,
        ticker_query: str,
        date_query: str,
        permatickers: List[int],
        date_params: List[Date],
        trading_days: Optional[Set[Date]]
) -> Dict[str, pd.DataFrame]:
    """Helper function for pulling data from table of frame data type

    Used in get_data call, behavior is not supported from outside of it; should not be used indirectly!

    Args:
        table_features: Dictionary of table names and sets of features in them to pull
        table: Which table to pull from in this current call
        ticker_col: Permaticker column name of the current table
        date_col: Date column name of the current table
        ticker_query: IN query for permatickers
        date_query: BETWEEN query for start and end date, could be >= or <= if only one provided
        permatickers: List of permatickers corresponding to ticker query
        date_params: List of dates corresponding to date query
        trading_days: Optionally provide list of dates to filter on (trading days). If not None, rows will be dropped
                      where date_col is not in this set of dates

    Returns:
        Dictionary of dataframes for each feature in table_features[table]
    """
    base_query = f"SELECT {','.join(table_features[table].union({ticker_col, date_col}))} FROM {table}"
    # If uses tickers then we know output will be dataframe for each output where cols = tickers, index = dates
    if ticker_query and date_query:
        query = f"{base_query} WHERE ({ticker_query}) AND {date_query}"
        params = permatickers + date_params
    elif ticker_query:
        query = f"{base_query} WHERE {ticker_query}"
        params = permatickers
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
    if trading_days is not None:
        data = data[data[date_col].isin(trading_days)]
    if data.duplicated(subset=[ticker_col, date_col]).any():
        raise ValueError(
            f"Data pulled from table: {table} including features: {table_features[table]} had duplicate rows"
            f" on the primary key index"
        )
    data = data.sort_values(date_col).set_index(date_col)

    # Convert to dictionary of features, {feature: pd.DataFrame}, and add to output
    data = create_attribute_dictionary(data, table_features[table])
    return data


def get_data(
        features: Optional[Iterable[str]] = None,
        start_date: Optional[Date] = None,
        end_date: Optional[Date] = None,
        permatickers: Optional[List[int]] = None,
        enforce_dtype: Optional[Union[str, List[str]]] = None,
        trading_only: Optional[bool] = False
) -> DataStruct:
    """Main query function for pulling any feature from SIF database

    This method assumes features are unique to one table. If a feature appears in more than one table, this function
    will have unexpected behavior.

    Args:
        features: Iterable of features to pull from database
        start_date: Start date of the range to pull data for
        end_date: End date of the range to pull data for
        permatickers: What permatickers, if any, to pull data for
        enforce_dtype: If provided, will ensure that the features provided match the provided dtype(s)
        trading_only: Boolean flag for whether or not to filter out non-trading days data when querying features using
                      date as index. Default False, nothing will be removed from the dataset

    Returns:
        Will return a dictionary where keys are the provided feature names and the corresponding values is the data
        pulled from the database for that feature. Features that use ticker in their query will be converted to a wide
        format and added as a dataframe. All other features will only be queried on date and will return a series for
        each feature.
    """
    if features is None:
        features = ALL_FEATURES
    if enforce_dtype is not None:
        if isinstance(enforce_dtype, str):
            enforce_dtype = [enforce_dtype]
        for dtype in enforce_dtype:
            if dtype not in TYPES:
                raise AttributeError(
                    f"Error when attempting to enforce dtype(s). Unexpected dtype encountered: {dtype}"
                )
        for feature in features:
            if FEATURE_TYPES[feature] not in enforce_dtype:
                raise ValueError(
                    f"Invalid feature encountered when enforcing dtype(s): {feature}\n{feature} has type"
                    f" {FEATURE_TYPES[feature]}, but the enforced dtype(s) are: {enforce_dtype}"
                )

    # Separates the features into their respective tables
    features = set(features)
    table_features = get_table_features(features)

    # Makes sure all features are accounted for
    found_features = reduce(lambda s, e: s | set(e), table_features.values(), set())
    if found_features != features:
        raise AttributeError(
            f"Was not able to find all features in the database's tables.\nMissing: {features - found_features}"
        )

    # If filtering non-trading days, and any feature actually uses date column, pull data for trading_days
    if trading_only and any(TABLE_INFO[table]['data_type'] in {FR, SER} for table in table_features):
        trading_days = get_data(
            {'is_trading'}, start_date=start_date, end_date=end_date, enforce_dtype=SER, trading_only=False
        )['is_trading']
        trading_days = set(trading_days[trading_days].index.tolist())
    else:
        trading_days = None

    output = {}
    for table in table_features:
        ticker_col = TABLE_INFO[table]['permaticker_col']
        ticker_query = ' OR '.join([f"{ticker_col} = %s"] * len(permatickers)) if permatickers is not None else ""

        # Build query for dates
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
        if data_type == FR:  # primary key is [ticker, date_col]
            data = _get_frame_data(
                table_features, table, ticker_col, date_col, ticker_query,
                date_query, permatickers, date_params, trading_days
            )
        elif data_type == SER:  # primary key is date column
            data = _get_series_data(table_features, table, date_col, date_query, date_params, trading_days)
        elif data_type == TI:  # primary key is ticker column
            data = _get_ticker_data(table_features, table, ticker_col, ticker_query, permatickers)
        else:
            raise ValueError(
                f"Invalid data_type for table: {table}. Does not support processing {data_type} type!"
            )
        output.update(data)

    # Make sure all features were queried and added to output properly
    if features - set(output.keys()):
        missing = features - set(output.keys())
        raise ValueError(
            f"Failed to pull all features from database.\nFailed with: {missing}. Please report this issue"
        )
    return output


def guess_data_type(data: Union[pd.Series, pd.DataFrame], feature: Optional[str] = None):
    """Basic function for detecting the datatype of an input

    Uses indexes and dimensions to fit datasets into either: 'frame', 'series', or 'ticker'

    Args:
        data: provided data to categorize into data type
        feature: If available, provide feature name to look up datatype from config

    Returns:
        string of 'frame', 'series', or 'ticker' corresponding to type the data fits
    """
    if feature is not None and feature in FEATURE_TYPES:
        return FEATURE_TYPES[feature]
    if data.ndim == 1:
        if isinstance(data.index, pd.core.indexes.datetimes.DatetimeIndex):
            return SER
        elif isinstance(data.index, pd.core.indexes.base.Index) and isinstance(data.index[0], int):
            return TI
        else:
            raise ValueError(
                f"Error while guessing type, data is 1 dimensional but does not have datetime index or "
                f"permaticker index!\nIndex: {type(data.index)}"
            )
    elif data.ndim == 2:
        if isinstance(data.index, pd.core.indexes.datetimes.DatetimeIndex):
            return FR
        else:
            raise ValueError(
                f"Error while guessing type, data is 2 dimensional but does not have datetime index!\n"
                f"Index: {type(data.index)}"
            )
    else:
        raise ValueError(
            f"Error while guessing type, data must be 1 or 2 dimensional!\nDimensions: {data.ndim}"
        )
