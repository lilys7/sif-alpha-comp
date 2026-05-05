"""
Manages the ticker universe for live trading.

Queries metadata for active US equities and caches the ordered list to disk
so the mapping between array positions and tickers stays consistent across
daily runs. Call load_universe(refresh=True) after a metadata update.
"""

import json
import os

import psycopg2

from sif.configs.db_config import CONNECTION_PARAMS

_CACHE_PATH = os.path.join(os.path.dirname(__file__), 'universe_cache.json')

_ACTIVE_EXCHANGES = ('NYSE', 'NASDAQ', 'NYSEARCA', 'BATS', 'NYSE ARCA')
_ACTIVE_CATEGORIES = (
    'Domestic Common Stock',
    'Domestic Common Stock Primary Class',
)


def load_universe(size: int, refresh: bool = False) -> list:
    """
    Return an ordered list of `size` active US equity tickers.

    Loads from the on-disk cache when available; queries the DB and writes
    the cache otherwise. Pass refresh=True to force a fresh DB query.
    """
    if not refresh and os.path.exists(_CACHE_PATH):
        with open(_CACHE_PATH) as f:
            cached = json.load(f)
        if len(cached) >= size:
            return cached[:size]

    tickers = _query_universe()
    with open(_CACHE_PATH, 'w') as f:
        json.dump(tickers, f)

    if len(tickers) < size:
        raise ValueError(
            f"Requested universe_size={size} but only {len(tickers)} active tickers found in metadata."
        )
    return tickers[:size]


def _query_universe() -> list:
    ex_placeholders = ','.join(['%s'] * len(_ACTIVE_EXCHANGES))
    cat_placeholders = ','.join(['%s'] * len(_ACTIVE_CATEGORIES))
    sql = f"""
        SELECT ticker FROM metadata
        WHERE isdelisted = 'N'
          AND exchange IN ({ex_placeholders})
          AND category IN ({cat_placeholders})
        ORDER BY ticker
    """
    params = list(_ACTIVE_EXCHANGES) + list(_ACTIVE_CATEGORIES)
    with psycopg2.connect(**CONNECTION_PARAMS) as cnx:
        with cnx.cursor() as cur:
            cur.execute(sql, params)
            return [row[0] for row in cur.fetchall()]
