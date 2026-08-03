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
from sif.siftools.abstractalpha import AbstractAlpha, HoldingsAwareAlpha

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
    return df.drop_duplicates('ticker').set_index('ticker')[factor].reindex(tickers)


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
    if not dates:
        raise ValueError("No trading dates found in equity_raw — cannot build alpha inputs.")
    if len(dates) < alpha.lookback:
        logger.warning(
            f"equity_raw has {len(dates)} trading dates but alpha.lookback is "
            f"{alpha.lookback}; proceeding with the shorter window."
        )
    logger.info(f"Data window: {dates[0]} → {dates[-1]} ({len(dates)} trading dates)")
    start_date = dates[0]
    ts_dates = pd.to_datetime(dates)
    data = {}

    for factor in alpha.factor_list:

        if factor in _EQUITY_FACTORS:
            df = _load_equity(tickers, factor, start_date)
            df.index = pd.to_datetime(df.index)
            data[factor] = df.reindex(ts_dates).ffill().bfill().values

        elif factor in _METADATA_FACTORS:
            series = _load_metadata(tickers, factor)
            data[factor] = np.tile(series.values, (len(dates), 1))

        else:
            df = _load_fundamental(tickers, factor, start_date)
            df.index = pd.to_datetime(df.index)
            data[factor] = df.reindex(ts_dates).ffill().values

    return data


# ---------------------------------------------------------------------------
# Holdings
# ---------------------------------------------------------------------------

def _get_current_positions(portfolio: Portfolio) -> dict:
    """
    Returns current Alpaca positions keyed by ticker symbol.

    get_positions() returns None when the Alpaca call errors; degrade to "treat
    the book as flat" rather than crashing the run on a transient API blip.
    """
    positions = portfolio.get_positions()
    if positions is None:
        logger.warning("Could not fetch positions from Alpaca; treating portfolio as flat")
        return {}
    return {pos.symbol: pos for pos in positions}


# ---------------------------------------------------------------------------
# Alpaca guardrails
# ---------------------------------------------------------------------------

def _apply_alpaca_guardrails(
    weights_vector: np.ndarray,
    tickers: List[str],
    portfolio: Portfolio,
    api,
) -> np.ndarray:
    """
    Enforces Alpaca trading rules on the raw weight vector returned by the alpha.
    Modifies weights in-place where needed and returns the cleaned vector.

    Rules enforced (in order):
      1. Static validation — NaN/inf, total exposure ≤ 1.0
      2. Minimum stock price — zeros out weights for sub-$1 stocks
      3. Account equity — removes all shorts if equity < $2,000
      4. ETB filter — zeros out short weights for non-shortable stocks
      5. Re-normalises total exposure to ≤ 1.0 after any removals
    """
    w = weights_vector.copy()

    # ── 1. Static validation ─────────────────────────────────────────────────
    violations = HoldingsAwareAlpha.validate_weights(w, tickers)
    for v in violations:
        logger.warning(f"[guardrail] {v}")
    # Replace any NaN/inf with 0 so downstream code doesn't blow up
    w = np.nan_to_num(w, nan=0.0, posinf=0.0, neginf=0.0)

    # ── 2. Minimum stock price ($1.00) ────────────────────────────────────────
    try:
        for i, ticker in enumerate(tickers):
            if w[i] == 0.0:
                continue
            latest = api.get_latest_trade(ticker)
            if latest.price < HoldingsAwareAlpha.MIN_STOCK_PRICE:
                logger.warning(
                    f"[guardrail] Removing {ticker} (price ${latest.price:.4f} "
                    f"< ${HoldingsAwareAlpha.MIN_STOCK_PRICE} minimum)"
                )
                w[i] = 0.0
    except Exception as e:
        logger.warning(f"[guardrail] Price check failed, skipping: {e}")

    # ── 3. Account equity check for shorting ($2,000 minimum) ─────────────────
    has_shorts = any(w < 0)
    if has_shorts:
        balance_info = portfolio.get_balance_information()
        if balance_info is None:
            logger.warning("[guardrail] Balance check failed, skipping short-equity check")
            balance_info = {}
        balance = sum(balance_info.values())
        if balance_info and balance < HoldingsAwareAlpha.ALPACA_MIN_SHORT_EQUITY:
            logger.warning(
                f"[guardrail] Account equity ${balance:.2f} is below Alpaca's "
                f"${HoldingsAwareAlpha.ALPACA_MIN_SHORT_EQUITY:.0f} minimum for "
                f"short selling. Removing all short positions."
            )
            w[w < 0] = 0.0

    # ── 4. ETB (Easy To Borrow) filter ────────────────────────────────────────
    short_tickers = [tickers[i] for i in range(len(tickers)) if w[i] < 0]
    if short_tickers:
        try:
            shortable = {
                a.symbol for a in api.list_assets(status='active')
                if getattr(a, 'easy_to_borrow', False)
            }
            for i, ticker in enumerate(tickers):
                if w[i] < 0 and ticker not in shortable:
                    logger.warning(
                        f"[guardrail] Removing short on {ticker}: "
                        f"not on Alpaca ETB list (hard to borrow)"
                    )
                    w[i] = 0.0
        except Exception as e:
            logger.warning(f"[guardrail] ETB check failed, keeping short signals: {e}")

    # ── 5. Re-normalise if removals pushed exposure > 1.0 ────────────────────
    # Scale to just under 1.0 rather than exactly 1.0 so floating-point rounding
    # can't leave the sum a hair above the leverage limit Portfolio.rebalance checks.
    total = float(np.abs(w).sum())
    if total > 1.0 + 1e-9:
        logger.warning(
            f"[guardrail] Total exposure {total:.4f} > 1.0 after filtering. "
            f"Scaling down proportionally."
        )
        w = w / total * (1.0 - 1e-9)

    return w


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

    tickers = load_universe(alpha.universe_size, refresh=True)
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

    logger.info("Fetching current positions from Alpaca...")
    current_positions = _get_current_positions(portfolio)
    logger.info(f"Currently holding {len(current_positions)} positions")

    logger.info("Loading market data from sif_live...")
    data = _build_data(alpha, tickers)

    logger.info("Calling generate_day()...")
    if isinstance(alpha, HoldingsAwareAlpha):
        alpha._universe_tickers = tickers   # lets the alpha map index → ticker → position
        weights_vector = np.array(alpha.generate_day(0, data, current_positions)).flatten()
        logger.info("Applying Alpaca guardrails...")
        weights_vector = _apply_alpaca_guardrails(weights_vector, tickers, portfolio, api_init)
    else:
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
