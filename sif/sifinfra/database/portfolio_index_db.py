from typing import Dict, List, Optional
import logging
import pandas as pd
import sif.siftools.sif_utils as su


def get_portfolio(portfolio_id: int) -> Dict[int, float]:
    """Queries the database for the given portfolio_id and
    returns a dictionary of alpha ids and their respective
    weights in the portfolio

    Raise error if portfolio_id does not exist in database
    """

    query = "SELECT alpha_id, weight FROM portfolio_index WHERE id = %s;"
    weights = su.execute_query(query, (portfolio_id,))

    # Check for failure of query
    if weights is None:
        logging.error("Portfolio does not exist in portfolio_index table.")
        raise KeyError("Portfolio does not exist in portfolio_index table.")

    weights = weights[1]

    # Check for invalid portfolio
    if len(weights) == 0:
        logging.error("Portfolio does not exist in portfolio_index table.")
        raise KeyError("Portfolio does not exist in portfolio_index table.")

    alpha_dict = {}
    for id, weight in weights:
        alpha_dict.update({id: float(weight)})

    return alpha_dict


def get_portfolios(portfolio_ids: Optional[List[int]] = None) -> pd.DataFrame:
    """Queries the database for a list of portfolio_ids and
    returns a pandas dataframe with the same format as the original table
    (columns [portfolio_id, alpha_id, weight])

    If portfolio_Ids is None, return all portfolios
    """

    flags = ("%s, " * len(portfolio_ids))[:-2]
    query = f"""SELECT id, alpha_id, weight
    FROM portfolio_index WHERE id IN ({flags});"""

    results = su.execute_query(query, portfolio_ids)
    return pd.DataFrame(results[1], columns=results[0])


def update_alpha_weight(alpha_id: int, portfolio_id: int,
                        new_weight: float) -> bool:
    """Update (or add new) alpha weight to a specified portfolio

    Return True if update was successful, False if:
    1) portfolio_id or alpha_id does not exist
    2) new_weight makes sum(portfolio_id.weights) > 1
    """

    # Check if alpha_id exists
    query = "SELECT * FROM alpha WHERE id = %s"
    results = su.execute_query(query, str(alpha_id))
    if results is None:
        logging.error("Alpha_ID does not exist in alphas table.")
        return False

    # Get all weight of portfolio except alpha being changed
    query = """SELECT weight
    FROM portfolio_index WHERE id = %s AND alpha_id != %s;"""
    results = su.execute_query(query, (portfolio_id, alpha_id))

    # Check if anything is returned
    if results is not None:
        weights = [i[0] for i in results[1]]

        # Check weights > 1
        if (float(sum(weights)) + new_weight) > 1:
            logging.error("Weights add up to more than 1")
            return False

    # Check for invalid portfolio ID
    query = "SELECT weight FROM portfolio_index WHERE id = %s;"
    results = su.execute_query(query, (portfolio_id,))
    if results is None or len(results[1]) == 0:
        logging.error("Portfolio ID does not exist in the table.")

    # Change alpha
    query = """UPDATE portfolio_index
    SET weight = %s
    WHERE alpha_id = %s AND id = %s;"""
    results = su.execute_query(query, (new_weight, alpha_id, portfolio_id),
                               commit=True)

    return True


def get_alpha(alpha_id: int) -> Dict[int, float]:
    """Queries the database for the given alpha_id and returns a dictionary
     of portfolio ids and the respective weights of the alpha_id in
     each respective portfolio

    Raise error if alpha_id does not exist in database
    """

    query = "SELECT id FROM alpha WHERE id = %s;"
    results = su.execute_query(query, (alpha_id,))

    if results is None or len(results[1]) == 0:
        raise Exception("Invalid alpha: alpha not in database")

    query = "SELECT id, weight FROM portfolio_index WHERE alpha_id = %s;"
    results = su.execute_query(query, (alpha_id,))

    if results is None:
        raise Exception("SQL error")

    weights_dict = {}
    for id, weight in results[1]:
        weights_dict.update({id: float(weight)})

    return weights_dict


def get_portfolio_weights(portfolio_id: int) -> Dict[str, float]:
    """Computes the current ticker holdings for the given portfolio

    This will be a bigger task, but wanted to note it here. This needs to
    first get_portfolio(portfolio_id) and then convert
    the weights of the alphas to the final weights
    for tickers in the portfolio's universe
    """

    portfolio = get_portfolio(portfolio_id)
    portfolio_weights = {}

    for alpha_id, alpha_weight in portfolio.items():
        query = """SELECT ticker, weight
        FROM alpha_holdings
        WHERE alpha_id = %s
        AND weight IS NOT NULL
        AND weight != 'NaN';"""
        results = su.execute_query(query, (alpha_id,))

        if results is None:
            logging.error(f"Alpha with id {alpha_id} does not have holdings")
            return None

        stock_weights = results[1]

        for ticker, weight in stock_weights:
            if ticker in portfolio_weights.keys():
                portfolio_weights[ticker] += float(weight) * alpha_weight
            else:
                portfolio_weights[ticker] = float(weight) * alpha_weight

    return portfolio_weights


def add_portfolio(alpha_weights: Dict[int, float], portfolio_id: Optional[int] = None) -> int:
    """Inserts a new portfolio_id into the portfolio index table given the corresponding alphas and weights

    I'm not sure if its worth allowing the user to select their own portfolio_id, 
    or just generate the next available id sequentially. Personally leaning towards just
    creating them sequentially, in which case the `portfolio_id` parameter can be removed.

    Returns:
       Int of new portfolio_id added to index

    Raises error:
        ValueError if sum(alpha_weights.values()) > 1
        KeyError if any(alpha_id not in ALPHA_TABLE for alpha_id in alpha_weights.keys())
        KeyError (if allowing user to select portfolio_id) if portfolio_id is already taken


     """

    # Check weights > 1
    if sum(alpha_weights.values()) > 1:
        raise ValueError("Alpha weights exceed limit of 1.")

    # Check that all alphas exist
    query = "SELECT id FROM alpha;"
    results = su.execute_query(query)
    alpha_ids = [i[0] for i in results[1]]
    for alpha_id in alpha_weights.keys():
        if alpha_id not in alpha_ids:
            raise KeyError(
                f"Alpha ID of {alpha_id} does not exist in alphas table."
                " Please Submit your alpha before trying to add it to a portfolio.")

    # Check if portfolio_id has already been taken
    query = "SELECT id FROM portfolio_index;"
    results = su.execute_query(query)
    taken_ids = list(set([i[0] for i in results[1]]))
    if portfolio_id in taken_ids:
        raise KeyError(f"Portfolio ID of {portfolio_id} is already taken. "
                       f"Taken IDs are {taken_ids}")

    # Insert values
    for alpha_id, weight in alpha_weights.items():
        query = """INSERT INTO portfolio_index (id, alpha_id, weight)
                   VALUES (%s, %s, %s);"""

        results = su.execute_query(query, (portfolio_id, alpha_id, weight))

    return portfolio_id
