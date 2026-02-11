# USELESS ATM
import datetime as dt
from typing import Iterable, Optional

import pandas as pd
import psycopg2

from sif.configs.config import settings
from sif.configs.db_config import CONNECTION_PARAMS


def load_equity_panel(
    start_date: Optional[dt.date] = None,
    end_date: Optional[dt.date] = None,
    tickers: Optional[Iterable[str]] = None,
) -> pd.DataFrame:
    """
    Load daily equity data (open, high, low, close, volume, dividends,
    closeunadj) from the `equity_raw` table as a MultiIndex DataFrame
    indexed by (date, ticker).

    Parameters
    ----------
    start_date : date, optional
        Start date. Defaults to settings['start_date'].date()
    end_date : date, optional
        End date. Defaults to settings['end_date'].date()
    tickers : iterable of str, optional
        Restrict output to these tickers.

    Returns
    -------
    DataFrame
        MultiIndex (date, ticker) with OHLCV columns.
    """
    if start_date is None:
        start_date = settings["start_date"].date()
    if end_date is None:
        end_date = settings["end_date"].date()

    where_clauses = ["date BETWEEN %(start)s AND %(end)s"]
    params: dict = {"start": start_date, "end": end_date}

    if tickers is not None:
        # Postgres ANY() works with Python lists
        where_clauses.append("ticker = ANY(%(tickers)s)")
        params["tickers"] = list(tickers)

    where_sql = " AND ".join(where_clauses)

    query = f"""
        SELECT
            date,
            ticker,
            open,
            high,
            low,
            close,
            volume,
            dividends,
            closeunadj
        FROM equity_raw
        WHERE {where_sql}
        ORDER BY date, ticker;
    """

    with psycopg2.connect(**CONNECTION_PARAMS) as conn:
        df = pd.read_sql(query, conn, params=params)

    df["date"] = pd.to_datetime(df["date"])
    df = df.set_index(["date", "ticker"]).sort_index()
    return df
