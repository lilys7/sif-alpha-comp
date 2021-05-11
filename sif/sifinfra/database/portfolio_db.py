import datetime
import logging
from collections import defaultdict
from typing import Dict, List, Optional, Union

import numpy as np
import pandas as pd

from sif.sifinfra.logging.logging import write_log
from sif.siftools import data_utils as du


def get_portfolio(portfolio_id: int) -> Dict[int, float]:
    """Query portfolio database for the alphas associated with a given portfolio_id and the respective weights

    Args:
        portfolio_id: id of portfolio in database to get alphas and weights for

    Raises:
        KeyError: If portfolio_id does not exist in the database

    Returns:
        Dictionary where keys are alpha ids in the given portfolio and the values are the weights for each alpha
    """
    raise_portfolio_not_found(portfolio_id=portfolio_id)
    query = "SELECT alpha_id, weight FROM portfolio_index WHERE id = %s;"
    weights = du.execute_query(query, (portfolio_id,))

    weights = weights[1]

    alpha_dict = {id_: float(weight) for id_, weight in weights}

    return alpha_dict


def get_portfolios(portfolio_ids: Optional[List[int]] = None) -> pd.DataFrame:
    """Queries the portfolio database for a list of portfolio ids, creating a dataframe with columns:
    [id, alpha_id, weight]

    Args:
        portfolio_ids: Optional list of portfolio ids to filter rows from the database for.
                       Default None, all portfolio ids will be queried. Default None.
    """
    if portfolio_ids is None:
        query = "SELECT id, alpha_id, weight FROM portfolio_index;"
    else:
        raise_portfolio_not_found(portfolio_id=portfolio_ids)
        flags = ", ".join("%s" for i in portfolio_ids)
        query = f"""SELECT id, alpha_id, weight
        FROM portfolio_index WHERE id IN ({flags});"""

    results = du.execute_query(query, portfolio_ids)
    return pd.DataFrame(results[1], columns=results[0])


def update_alpha_weight(alpha_id: int, portfolio_id: int, new_weight: float) -> bool:
    """Updates (or add new) alpha weight to a specified portfolio

    Args:
        alpha_id: id of alpha to add/update weight for in the given portfolio id
        portfolio_id: id of portfolio to modify or add alpha weight to
        new_weight: weight to set alpha id to in the given portfolio id

    Raises:
        KeyError: alpha id or portfolio id does not exist
        ValueError: new weight would make the total weight of the portfolio id greater than 1

    Returns:
        True if update was successful
    """

    # Check if alpha_id exists
    raise_alpha_not_found(alpha_id)

    # Get weights of portfolio (checks portfolio existance)
    results = get_portfolio(portfolio_id)

    # Get weights of all alphas except one being changed
    weights = [weight for i, weight in results.items() if i != alpha_id]

    # Check weights > 1
    total = float(sum(weights)) + new_weight
    if total > 1:
        logging.error(
            f"Changing the weight for alpha_id: {alpha_id} in portfolio: "
            f"{portfolio_id} to {new_weight} would cause the total weight of the portfolio"
            f"to be {total} > 1"
        )
        raise ValueError(
            f"Changing the weight for alpha_id: {alpha_id} in portfolio: "
            f"{portfolio_id} to {new_weight} would cause the total weight of the portfolio"
            f"to be {total} > 1"
        )

    # Check if weight already exists
    if alpha_id in results.keys():
        # Change alpha
        query = """UPDATE portfolio_index
        SET weight = %s
        WHERE alpha_id = %s AND id = %s;"""
        params = (new_weight, alpha_id, portfolio_id)
    else:
        # Insert alpha
        query = """INSERT INTO portfolio_index (id, alpha_id, weight)
        VALUES (%s, %s, %s);"""
        params = (portfolio_id, alpha_id, new_weight)
    results = du.execute_query(query, params, commit=True)
    return True


def get_alpha(alpha_id: int) -> Dict[int, float]:
    """Queries the portfolio database for the given alpha_id

    Args:
        alpha_id: id of alpha to query portfolio database for

    Raises:
        KeyError: Alpha id does not exist in database
        Exception: SQL query failed

    Returns:
        Dictionary of portfolio ids and the respective weights of the alpha_id in each respective portfolio
    """

    # Checks for alpha existence
    raise_alpha_not_found(alpha_id)

    query = "SELECT id, weight FROM portfolio_index WHERE alpha_id = %s;"
    results = du.execute_query(query, (alpha_id,))

    weights_dict = {id_: float(weight) for id_, weight in results[1]}

    return weights_dict


def get_portfolio_weights(portfolio_id: int, date: Optional[datetime.date] = datetime.date.today()) -> Dict[str, float]:
    """Computes the current ticker holdings for the given portfolio

    Args:
        portfolio_id: id of portfolio in database

    Raises:
        KeyError: portfolio id does not exist in database

    Returns:
        Dictionary where keys are tickers and the values are the corresponding weights for that ticker in the portfolio
    """

    portfolio = get_portfolio(portfolio_id)
    portfolio_weights = defaultdict(float, portfolio)

    flags = ", ".join(["%s" for _ in portfolio_weights])
    query = f"""SELECT alpha_id, ticker, weight FROM alpha_holdings
                WHERE alpha_id IN ({flags})
                AND date = %s
                AND weight IS NOT NULL"""
    inserts = tuple([id for id in portfolio.keys()] + [date])

    results = du.execute_query(query, inserts)

    stock_weights = results[1]
    stocks = [i[1] for i in stock_weights]
    holdings = {ticker: 0 for ticker in stocks}

    for alpha_id, alpha_weight in portfolio.items():
        for result in stock_weights:
            if result[0] == alpha_id:
                holdings[result[1]] += alpha_weight * float(result[2])

    return holdings


def add_portfolio(alpha_weights: Dict[int, float], portfolio_name: Optional[str] = None,
                  description: Optional[str] = None, public_api_key: Optional[str] = None,
                  private_api_key: Optional[str] = None) -> str:
    """Inserts a new portfolio_id into the portfolio index table given the corresponding alphas and weights.
    Args:
            portfolio_id: id of portfolio to modify
            portfolio_name: name of the portfolio
            description: description of the portfolio
            public_api_key: public api key
            private_api_key: private api key

    Raises error:
        ValueError: sum(alpha_weights.values()) > 1
        ValueError: portfolio already in database
        KeyError: one or more alpha ids in alpha_weights not found in the alpha database

    Returns:
       str of new portfolio_name added to database
    """
    # Checks for portfolio existence
    try:
        if raise_portfolio_not_found(portfolio_name=portfolio_name):
            write_db_error_log(
                f"Portfolio named {portfolio_name} already in database")
            raise ValueError(
                f"Portfolio named {portfolio_name} already in database")
    except KeyError:
        pass

    # Check that all alphas exist
    raise_alpha_not_found(list(alpha_weights.keys()))

    # Check weights > 1
    if sum(alpha_weights.values()) > 1:
        raise ValueError("Alpha weights exceed limit of 1.")

    inserts = []
    for alpha_id, weight in alpha_weights.items():
        inserts.extend([alpha_id, weight])
    inserts = tuple(inserts)

    # Insert into portfolio_metadata table
    query = """
        INSERT INTO portfolio_metadata
         (name, description, public_api_key, private_api_key)
         VALUES (%s, %s, %s, %s);
    """
    params = (portfolio_name, description, public_api_key, private_api_key)
    du.execute_query(query, params, commit=True)

    # Insert into portfolio_index table
    portfolio_id = get_portfolio_id_from_name(portfolio_name)
    flags = ", ".join(f"({portfolio_id} ,%s, %s)" for _ in alpha_weights)
    query = "INSERT INTO portfolio_index (id, alpha_id, weight) VALUES " + \
        flags + ";"
    du.execute_query(query, inserts, commit=True)

    return portfolio_name


def _purge_portfolio(portfolio_id: int) -> bool:
    """Removes orders and and returns for a portfolio"""
    query = f"DELETE FROM orders WHERE portfolio_id={portfolio_id};"
    query2 = f"DELETE FROM portfolio_returns WHERE portfolio_id = {portfolio_id};"
    du.execute_query(query, commit=True)
    du.execute_query(query2, commit=True)
    return True


def remove_portfolio(portfolio_id: Optional[int] = None, portfolio_name: Optional[str] = None, purge: bool = False
                     ) -> bool:
    """ Removes given portfolio_id or portfolio_name from the portfolio index and metadata tables
        If both args are given, this method will default to using the ID
            Args:
            portfolio_id: id of portfolio to remove
            portfolio_name: name of portfolio to remove
            purge: flag if to also remove orders and returns
            If both args are given only performs remove on ID
        Raises:
            KeyError: portfolio not in database
            KeyError: No values given
        Returns:
           True if portfolio removed
        """
    # Checks for portfolio existence
    if portfolio_id is not None:
        raise_portfolio_not_found(portfolio_id=portfolio_id)
    elif portfolio_name is not None:
        portfolio_id = get_portfolio_id_from_name(portfolio_name)
    else:
        write_db_error_log("No values given on remove")
        raise KeyError("No values given on remove")

    query = f"DELETE FROM portfolio_metadata WHERE id ={portfolio_id};"
    query2 = f"DELETE FROM portfolio_index WHERE id = {portfolio_id};"
    du.execute_query(query, commit=True)
    du.execute_query(query2, commit=True)

    if purge:
        _purge_portfolio(portfolio_id)
    return True


def edit_portfolio(portfolio_id: int = None, portfolio_name: str = None, description: str = None,
                   public_api_key: Optional[str] = None, private_api_key: Optional[str] = None,
                   alpha_weights: Optional[Dict[int, float]] = None) -> bool:
    """Updates a (or adds a new) portfolio
        Args:
            portfolio_id: id of portfolio to modify
            portfolio_name: new name of the portfolio
            description: new description of the portfolio
            public_api_key: new public api key?/or if creating a new portfolio
            private_api_key: new private api key?/or if creating a new portfolio
            alpha_weights: alpha weights for creating a new portfolio

        Raises:
            KeyError: portfolio_id does not exist on edit
        Returns:
            True if update or creation was successful
        """
    if portfolio_id is None:
        add_portfolio(alpha_weights, portfolio_name, description, public_api_key, private_api_key)
        return True
    else:
        # Check if portfolio exists
        raise_portfolio_not_found(portfolio_id=portfolio_id)

        # Change portfolio
        str_params = []
        params = []
        if portfolio_name:
            str_params.append("name = %s")
            params.append(portfolio_name)
        if description:
            str_params.append("description = %s")
            params.append(description)
        if public_api_key:
            str_params.append("public_api_key = %s")
            params.append(public_api_key)
        if private_api_key:
            str_params.append("private_api_key = %s")
            params.append(private_api_key)

        if len(params) == 0:
            write_db_error_log("No values provided on edit.")
            raise KeyError("No values provided on edit.")

        query = f"UPDATE portfolio_metadata SET {', '.join(param for param in str_params)} WHERE id={portfolio_id};"
        du.execute_query(query, params, commit=True)
        return True


def add_returns(portfolio_id: int, returns: Dict[str, float]) -> bool:
    """Adds returns for a given portfolio
        Args:
            portfolio_id: id of portfolio to modify
            returns: dictionary containing the dates and returns

        Raises:
            KeyError: portfolio id does not exist

        Returns:
            True if addition was successful
        """
    # Check if portfolio exists
    raise_portfolio_not_found(portfolio_id=portfolio_id)

    # Insert values
    flags = ", ".join("(%s, %s, %s)" for _ in returns)

    inserts = []
    for date, ret in returns.items():
        inserts.extend([portfolio_id, date, ret])
    inserts = tuple(inserts)

    # Insert into portfolio_returns table
    query = "INSERT INTO portfolio_returns (portfolio_id, date, returns) VALUES " + \
        flags + ";"
    du.execute_query(query, inserts, commit=True)
    return True


def raise_portfolio_not_found(portfolio_id: Union[int, List[int]] = None,
                              portfolio_name: Union[str, List[str]] = None) -> bool:
    """ Checks the database to check if the given portfolio ID or portfolio name exists
    Args:
        portfolio_id: id or ids of portfolio to look for
        portfolio_name: name or names of portfolio to look for
        If both args are given, only checks for the portfolio_id
    Raises:
        KeyError: Both portfolio_id and portfolio_name none
        KeyError: Portfolio not in database
    Returns:
       true if portfolio in database
    """
    if portfolio_id is not None:
        portfolio_id = confirm_list(portfolio_id)
        message_str = "Portfolio Ids: "
        query = f"SELECT id FROM portfolio_metadata WHERE id IN ({', '.join(str(id) for id in portfolio_id)});"
        return _raise_not_found_helper(portfolio_id, query, message_str)
    elif portfolio_name is not None:
        portfolio_name = confirm_list(portfolio_name)
        message_str = "Portfolio named: "
        query = f"""SELECT name FROM portfolio_metadata WHERE name IN """ \
                f"""({', '.join("'"+str(name)+"'" for name in portfolio_name)});"""
        return _raise_not_found_helper(portfolio_name, query, message_str)


def raise_alpha_not_found(alpha_id: Union[int, List[int]]) -> bool:
    """ Checks the database to check if the given alpha exists in the database
    Args:
        alpha_id: id or ids of alpha to look for
    Raises:
        KeyError: Alpha not in database
    Returns:
       true if alpha(s) in database
    """
    if alpha_id is not None:
        alpha_id = confirm_list(alpha_id)
        message_str = "Alpha Ids: "
        query = f"SELECT id FROM alpha WHERE id IN ({', '.join(str(id) for id in alpha_id)});"
        return _raise_not_found_helper(alpha_id, query, message_str)


def _raise_not_found_helper(data: List, query: str, message_str: str) -> bool:
    """Performs the not found check given a query, message string and data to look for
    Args:
        data: data to look for in db
        query: query to check for the given data
        message_str: message to output in the error message if not found
    Raises:
        KeyError: datq not in database
    Returns:
       true if data in database
    """
    data = list(map(str, data))
    try:
        results = du.execute_query(query)
        if _check_results(results):
            results = results[1]
            diff = np.setdiff1d(data, [str(r[0]) for r in results])
            if len(diff) > 0:
                message_str += f"{', '.join(str(id) for id in diff)} not in database."
                write_db_error_log(message_str)
                raise KeyError(message_str)
            else:
                return True
        else:
            raise ValueError
    except ValueError:
        message_str += f"{', '.join(str(id) for id in data)} not in database."
        write_db_error_log(message_str)
        raise KeyError(message_str)


def get_portfolio_id_from_name(portfolio_name: str) -> int:
    """ Returns the id that matches the given portfolio name
        Args:
            portfolio_name: name of portfolio to look for
        Raises:
            KeyError: portfolio does not exist
        Returns:
           int value of portfolio_id in database
        """
    raise_portfolio_not_found(portfolio_name=portfolio_name)
    query = f"SELECT id FROM portfolio_metadata WHERE name = '{portfolio_name}';"
    results = du.execute_query(query)
    return results[1][0][0]


def get_portfolio_ids_from_names(portfolio_names: List[str]) -> Dict[str, int]:
    """ Returns the ids that matches the given portfolio names
        Args:
            portfolio_names: list of names of portfolios to look for
        Raises:
            KeyError: portfolios do not exist
        Returns:
            dict values of portfolio_names to portfolio_id
        """
    raise_portfolio_not_found(portfolio_name=portfolio_names)
    query = f"""SELECT id,name FROM portfolio_metadata WHERE name IN """ \
            f"""({', '.join("'" + str(name) + "'" for name in portfolio_names)});"""
    results = du.execute_query(query)
    return {r[1]: r[0] for r in results[1]}


def get_portfolio_metadata(portfolio_id):
    """Returns metadata for a specified portfolio

    Args:
        portfolio_id:

    Returns:
        dictionary of metadata
    """
    raise_portfolio_not_found(portfolio_id=portfolio_id)
    query = f"SELECT * FROM portfolio_metadata WHERE id = {portfolio_id}"
    results = du.execute_query(query)
    return dict(zip(results[0], list(results[1][0])))


def write_db_error_log(error_msg: str):
    """Writes a DB error with the given error message to the logger
        """
    write_log(error_msg, source=6, type=4)


def _check_results(results) -> bool:
    """Checks results from execute query to make sure they are not empty"""
    return not (results is None or len(results[1]) == 0)


def confirm_list(data):
    """Ensures the given data will always be a 1d list"""
    if isinstance(data, list):
        return data
    return [data]
