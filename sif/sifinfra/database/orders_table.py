from datetime import datetime
from typing import Dict, List, Union

import sif.sifinfra.database.portfolio_db as pdb
from sif.siftools.data_utils import execute_query


def write_order(portfolio_id: Union[int, list], ticker: Union[str, list], amount: Union[int, list]):
    """
    Writes order(s) into the database with the given params.

    Args:
        portfolio_id: id(s) of portfolio in database to add order(s)
        ticker: stock ticker(s) to write order(s)
        amount: quantities purchased if positive, or sold if negative

    Raises error:
        KeyError: portfolio_id does not exist
        KeyError: ticker and amounts lists have different lengths

    Returns True if inserted
    """

    # Check if portfolio_id exists
    portfolio_id = pdb.confirm_list(portfolio_id)
    pdb.raise_portfolio_not_found(portfolio_id=portfolio_id)

    ticker = pdb.confirm_list(ticker)
    amount = pdb.confirm_list(amount)

    if len(ticker) != len(amount):
        pdb.write_db_error_log("Invalid length of ticker and amount parameters")
        raise KeyError("Invalid length of ticker and amount parameters")

    db_params = []
    for id in portfolio_id:
        for params in zip(ticker, amount):
            db_params.extend((id, *params))

    flags = ", ".join("(%s, %s, %s)" for _ in ticker for _ in portfolio_id)
    query = "INSERT INTO orders (portfolio_id, ticker, amount) VALUES " + flags + ";"
    execute_query(
        query, db_params, commit=True)
    return True


def get_orders(portfolio_id: Union[int, List[int]] = None,
               ticker: Union[str, List[str]] = None,
               time_start: datetime = None,
               time_end: datetime = None,
               limit: int = -1,
               order_time_desc: bool = True) -> List[Dict]:
    """
    Querys the orders table and returns all orders within the specified
    bounds. Returns an array of dictionary objects.

    Ex:
    [{
        'portfolio_id': 1,
        'ticker': 'MSFT',
        'amount': 3,
        'time': datetime.obj
    } ... ]

    Args:
        portfolio_id: id of portfolio in database to get orders for
        ticker: stock ticker to get orders for
        time_start: starting time point for orders
        time_end: ending time point for orders
        limit: limit for orders returned - if none provided returns all
        order_time_desc: flag to return by time desc or asc order - defaults to desc

    Raises:
        KeyError: If results of query are none

    Returns:
        List of dictionary objects with order data.
    """

    query = "SELECT * FROM orders"
    flags = []
    args = []

    if portfolio_id is not None:
        portfolio_id = pdb.confirm_list(portfolio_id)
        flags.append(f"portfolio_id IN ({', '.join('%s' for _ in portfolio_id)})")
        args.extend(portfolio_id)

    if ticker is not None:
        ticker = pdb.confirm_list(ticker)
        flags.append(f"ticker IN ({', '.join('%s' for _ in ticker)})")
        args.extend(ticker)

    if time_start is not None:
        flags.append("time > %s")
        args.append(time_start)

    if time_end is not None:
        flags.append("time < %s")
        args.append(time_end)

    if len(flags) > 0:
        query += " WHERE " + " AND ".join(flags)

    query += " ORDER BY time"
    if order_time_desc:
        query += " DESC"
    if limit != -1:
        query += " LIMIT %s"
        args.append(limit)
    query += ";"

    try:
        results = execute_query(query, tuple(args))
        data = results[1]
    except ValueError:
        pdb.write_db_error_log("No orders found for specified args")
        raise KeyError("No orders found for specified args")

    return [{"portfolio_id": order[1], "ticker": order[2], "amount": order[3], "time": order[4]} for order in data]
