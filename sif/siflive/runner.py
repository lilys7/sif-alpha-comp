"""
Daily alpha runner for live trading against Alpaca.

Usage:
    from sif.siflive.runner import run
    run(MyAlpha(), paper=True)
"""

import datetime
from typing import Dict, List

import alpaca_trade_api as tradeapi
import numpy as np
import pandas as pd
import psycopg2
from loguru import logger

from sif.configs.db_config import CONNECTION_PARAMS, portfolio_alpaca_api_keys
from sif.siflive.execution_apis.alpaca_execution_api import AlpacaExecutionAPI
from sif.siflive.portfolio import Portfolio
from sif.siflive.universe import load_universe
from sif.siftools.abstractalpha import AbstractAlpha

_EQUITY_FACTORS = {'open', 'high', 'low', 'close', 'volume', 'dividends', 'closeunadj'}
_METADATA_FACTORS = {
    'sector', 'industry', 'exchange', 'sicsector', 'sicindustry',
    'famasector', 'famaindustry', 'category', 'scalemarketcap', 'scalerevenue',
}


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def _trading_dates(lookback: int) -> List[datetime.date]:
    sql = "SELECT DISTINCT date FROM equity_raw ORDER BY date DESC LIMIT %s"
    with psycopg2.connect(**CONNECTION_PARAMS) as cnx:
        with cnx.cursor() as cur:
            cur.execute(sql, (lookback,))
            return sorted(row[0] for row in cur.fetchall())


def _load_equity(tickers: List[str], factor: str, start_date: datetime.date) -> pd.DataFrame:
    ph = ','.join(['%s'] * len(tickers))
    sql = f"SELECT date, ticker, {factor} FROM equity_raw WHERE ticker IN ({ph}) AND date >= %s ORDER BY date"
    with psycopg2.connect(**CONNECTION_PARAMS) as cnx:
        df = pd.read_sql_query(sql, cnx, params=tickers + [start_date])
    return df.pivot(index='date', columns='ticker', values=factor).reindex(columns=tickers)


def _load_metadata(tickers: List[str], factor: str) -> pd.Series:
    ph = ','.join(['%s'] * len(tickers))
    sql = f"SELECT ticker, {factor} FROM metadata WHERE ticker IN ({ph})"
    with psycopg2.connect(**CONNECTION_PARAMS) as cnx:
        df = pd.read_sql_query(sql, cnx, params=tickers)
    return df.set_index('ticker')[factor].reindex(tickers)


def _load_fundamental(tickers: List[str], factor: str, start_date: datetime.date) -> pd.DataFrame:
    ph = ','.join(['%s'] * len(tickers))
    sql = (
        f"SELECT calendardate, ticker, {factor} FROM fundamental_clean "
        f"WHERE ticker IN ({ph}) AND calendardate >= %s ORDER BY calendardate"
    )
    with psycopg2.connect(**CONNECTION_PARAMS) as cnx:
        df = pd.read_sql_query(sql, cnx, params=tickers + [start_date])
    if df.empty:
        return pd.DataFrame(columns=tickers)
    return (
        df.pivot(index='calendardate', columns='ticker', values=factor)
        .reindex(columns=tickers)
        .ffill()
    )


def _build_data(alpha: AbstractAlpha, tickers: List[str]) -> Dict[str, np.ndarray]:
    """Return {factor: ndarray of shape (lookback, universe_size)} for generate_day()."""
    dates = _trading_dates(alpha.lookback)
    start_date = dates[0]
    ts_dates = pd.to_datetime(dates)
    data = {}

    for factor in alpha.factor_list:
        if factor == 'holdings':
            continue  # injected separately from Alpaca

        if factor in _EQUITY_FACTORS:
            df = _load_equity(tickers, factor, start_date)
            df.index = pd.to_datetime(df.index)
            data[factor] = df.reindex(ts_dates).values

        elif factor in _METADATA_FACTORS:
            series = _load_metadata(tickers, factor)
            data[factor] = np.tile(series.values, (len(dates), 1))

        else:
            df = _load_fundamental(tickers, factor, start_date)
            df.index = pd.to_datetime(df.index)
            data[factor] = df.reindex(ts_dates).ffill().values

    return data


# ---------------------------------------------------------------------------
# Holdings vector
# ---------------------------------------------------------------------------

def _current_holdings_vector(portfolio: Portfolio, tickers: List[str]) -> np.ndarray:
    """Current Alpaca positions as a weight vector aligned to the universe."""
    positions = portfolio.get_positions()
    balance = sum(portfolio.get_balance_information().values())
    weights = {}
    if balance > 0:
        for pos in positions:
            weights[pos.symbol] = float(pos.value) / balance
    return np.array([weights.get(t, 0.0) for t in tickers])


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def run(alpha: AbstractAlpha, paper: bool = True):
    """
    Execute one day of the alpha: load data, call generate_day(), rebalance.

    Args:
        alpha:  An instantiated AbstractAlpha subclass.
        paper:  True → paper trading, False → live money. Defaults to True.
    """
    logger.info(f"=== Running '{alpha.name}' | paper={paper} ===")

    tickers = load_universe(alpha.universe_size)
    logger.info(f"Universe: {len(tickers)} tickers")

    keys = portfolio_alpaca_api_keys[alpha.portfolio_id]
    base_url = (
        'https://paper-api.alpaca.markets' if paper
        else 'https://api.alpaca.markets'
    )
    api_init = tradeapi.REST(keys['public'], keys['secret'], base_url=base_url)
    execution_api = AlpacaExecutionAPI(api_initializer=api_init)

    portfolio = Portfolio(
        execution_api_class=AlpacaExecutionAPI,
        is_paper_portfolio=paper,
        api_public_key=keys['public'],
        api_secret_key=keys['secret'],
    )
    portfolio.execution_api = execution_api

    logger.info("Loading market data from sif_live...")
    data = _build_data(alpha, tickers)

    if 'holdings' in (alpha.factor_list or []):
        holdings = _current_holdings_vector(portfolio, tickers)
        data['holdings'] = np.tile(holdings, (alpha.lookback, 1))
        logger.info(f"Injected holdings: {int((holdings != 0).sum())} open positions")

    if 'close' in data:
        c = data['close']
        finite_pct = np.isfinite(c).mean() * 100
        logger.info(f"close array shape={c.shape}  finite={finite_pct:.1f}%  row0_sample={c[0, :5]}  row-1_sample={c[-1, :5]}")

    logger.info("Calling generate_day()...")
    weights_vector = np.array(alpha.generate_day(0, data)).flatten()

    weights_dict = {
        tickers[i]: float(weights_vector[i])
        for i in range(len(tickers))
        if weights_vector[i] != 0.0
    }
    logger.info(f"Target: {len(weights_dict)} positions")

    orders = portfolio.rebalance(weights_dict)
    filled = [o for o in orders if o is not None]
    logger.info(f"Submitted {len(filled)} orders")
    for order in filled:
        logger.info(f"  {order}")

    logger.info("=== Done ===")
