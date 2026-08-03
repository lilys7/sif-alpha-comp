"""
Manages the ticker universe for live trading.

Queries metadata for active US equities and caches the ordered list to disk
so the mapping between array positions and tickers stays consistent across
daily runs. Call load_universe(refresh=True) after a metadata update.
"""

import json
import os

import psycopg2
from loguru import logger

from sif.configs.db_config import CONNECTION_PARAMS

_CACHE_PATH = os.path.join(os.path.dirname(__file__), 'universe_cache.json')

_ACTIVE_EXCHANGES = ('NYSE', 'NASDAQ', 'NYSEARCA', 'BATS', 'NYSE ARCA')
_ACTIVE_CATEGORIES = (
    'Domestic Common Stock',
    'Domestic Common Stock Primary Class',
)


def _read_cache() -> list:
    """Return the cached ticker list, or [] if there is no readable cache."""
    if not os.path.exists(_CACHE_PATH):
        return []
    try:
        with open(_CACHE_PATH) as f:
            return json.load(f)
    except Exception as e:
        logger.warning(f"[universe] Cache at {_CACHE_PATH} is unreadable: {e}")
        return []


def load_universe(size: int, refresh: bool = False) -> list:
    """
    Return an ordered list of `size` active US equity tickers.

    Loads from the on-disk cache when available; queries the DB and writes
    the cache otherwise. Pass refresh=True to force a fresh DB query.

    The daily trading run must not be blocked by a database problem, so a
    failed or short refresh falls back to the last good cache rather than
    raising. Only a failure with no usable cache to fall back on is fatal.
    """
    cached = _read_cache()

    if not refresh and len(cached) >= size:
        logger.info(f"[universe] Using cached universe ({len(cached)} tickers)")
        return cached[:size]

    try:
        tickers = _query_universe()
    except Exception as e:
        if len(cached) >= size:
            logger.warning(
                f"[universe] DB query failed ({e}). Falling back to cached "
                f"universe ({len(cached)} tickers)."
            )
            return cached[:size]
        raise

    # Only overwrite the cache once the fresh result is known to be usable —
    # a short query result must not clobber a good cache.
    if len(tickers) >= size:
        try:
            with open(_CACHE_PATH, 'w') as f:
                json.dump(tickers, f)
        except Exception as e:
            logger.warning(f"[universe] Could not write cache: {e}")
        logger.info(f"[universe] Refreshed from DB ({len(tickers)} tickers)")
        return tickers[:size]

    if len(cached) >= size:
        logger.warning(
            f"[universe] DB returned only {len(tickers)} tickers (need {size}). "
            f"Keeping cached universe ({len(cached)} tickers)."
        )
        return cached[:size]

    raise ValueError(
        f"Requested universe_size={size} but only {len(tickers)} active tickers found in metadata."
    )


_SCALE_ORDER = [
    '6 - Mega',
    '5 - Large',
    '4 - Mid',
    '3 - Small',
    '2 - Micro',
    '1 - Nano',
]


def _query_universe() -> list:
    # Filter to table='SEP' — Sharadar stores one metadata row per dataset
    # (SEP for prices, SF1 for fundamentals), so without this filter every
    # ticker appears twice. SEP is correct since the alpha uses price data.
    #
    # Order by scalemarketcap descending so load_universe(N) always returns
    # the N largest, most liquid stocks rather than the first N alphabetically.
    ex_placeholders = ','.join(['%s'] * len(_ACTIVE_EXCHANGES))
    cat_placeholders = ','.join(['%s'] * len(_ACTIVE_CATEGORIES))
    scale_cases = ' '.join(f"WHEN %s THEN {i}" for i, _ in enumerate(_SCALE_ORDER))
    sql = f"""
        SELECT ticker FROM metadata
        WHERE "table" = 'SEP'
          AND isdelisted = 'N'
          AND exchange IN ({ex_placeholders})
          AND category IN ({cat_placeholders})
        ORDER BY
            CASE scalemarketcap
                {scale_cases}
                ELSE {len(_SCALE_ORDER)}
            END,
            ticker
    """
    params = list(_ACTIVE_EXCHANGES) + list(_ACTIVE_CATEGORIES) + _SCALE_ORDER
    with psycopg2.connect(**CONNECTION_PARAMS) as cnx:
        with cnx.cursor() as cur:
            cur.execute(sql, params)
            return [row[0] for row in cur.fetchall()]
