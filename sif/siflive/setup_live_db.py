"""
One-time setup script to create the local live trading database.

Run once from the repo root:
    python sif/siflive/setup_live_db.py

Creates:
  - database: sif_live
  - user: live_trader (password: live_trader_pass — change this)
  - tables: equity_raw, fundamental_raw, metadata, fundamental_clean

After running, set these env vars before running any live trading scripts:
    export SIFDB=sif_live
    export SIFHOST=localhost
    export SIFPORT=5432
    export SIFUSER=live_trader
    export SIFSECRET=live_trader_pass
"""

import subprocess
import sys

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

# ---------------------------------------------------------------------------
# Config — change password before use
# ---------------------------------------------------------------------------
DB_NAME = "sif_live"
DB_USER = "live_trader"
DB_PASSWORD = "live_trader_pass"
DB_HOST = "localhost"
DB_PORT = 5432


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS equity_raw (
    ticker          TEXT        NOT NULL,
    date            DATE        NOT NULL,
    open            FLOAT,
    high            FLOAT,
    low             FLOAT,
    close           FLOAT,
    volume          FLOAT,
    dividends       FLOAT,
    closeunadj      FLOAT,
    lastupdated     DATE,
    PRIMARY KEY (ticker, date)
);

CREATE TABLE IF NOT EXISTS fundamental_raw (
    ticker          TEXT        NOT NULL,
    dimension       TEXT        NOT NULL,
    calendardate    DATE,
    datekey         DATE        NOT NULL,
    reportperiod    DATE        NOT NULL,
    lastupdated     DATE,
    accoci          FLOAT, assets         FLOAT, assetsavg      FLOAT,
    assetsc         FLOAT, assetsnc       FLOAT, assetturnover  FLOAT,
    bvps            FLOAT, capex          FLOAT, cashneq        FLOAT,
    cashnequsd      FLOAT, cor            FLOAT, consolinc      FLOAT,
    currentratio    FLOAT, de             FLOAT, debt           FLOAT,
    debtc           FLOAT, debtnc         FLOAT, debtusd        FLOAT,
    deferredrev     FLOAT, depamor        FLOAT, deposits       FLOAT,
    divyield        FLOAT, dps            FLOAT, ebit           FLOAT,
    ebitda          FLOAT, ebitdamargin   FLOAT, ebitdausd      FLOAT,
    ebitusd         FLOAT, ebt            FLOAT, eps            FLOAT,
    epsdil          FLOAT, epsusd         FLOAT, equity         FLOAT,
    equityavg       FLOAT, equityusd      FLOAT, ev             FLOAT,
    evebit          FLOAT, evebitda       FLOAT, fcf            FLOAT,
    fcfps           FLOAT, fxusd          FLOAT, gp             FLOAT,
    grossmargin     FLOAT, intangibles    FLOAT, intexp         FLOAT,
    invcap          FLOAT, invcapavg      FLOAT, inventory      FLOAT,
    investments     FLOAT, investmentsc   FLOAT, investmentsnc  FLOAT,
    liabilities     FLOAT, liabilitiesc   FLOAT, liabilitiesnc  FLOAT,
    marketcap       FLOAT, ncf            FLOAT, ncfbus         FLOAT,
    ncfcommon       FLOAT, ncfdebt        FLOAT, ncfdiv         FLOAT,
    ncff            FLOAT, ncfi           FLOAT, ncfinv         FLOAT,
    ncfo            FLOAT, ncfx           FLOAT, netinc         FLOAT,
    netinccmn       FLOAT, netinccmnusd   FLOAT, netincdis      FLOAT,
    netincnci       FLOAT, netmargin      FLOAT, opex           FLOAT,
    opinc           FLOAT, payables       FLOAT, payoutratio    FLOAT,
    pb              FLOAT, pe             FLOAT, pe1            FLOAT,
    ppnenet         FLOAT, prefdivis      FLOAT, price          FLOAT,
    ps              FLOAT, ps1            FLOAT, receivables    FLOAT,
    retearn         FLOAT, revenue        FLOAT, revenueusd     FLOAT,
    rnd             FLOAT, roa            FLOAT, roe            FLOAT,
    roic            FLOAT, ros            FLOAT, sbcomp         FLOAT,
    sgna            FLOAT, sharefactor    FLOAT, sharesbas      FLOAT,
    shareswa        FLOAT, shareswadil    FLOAT, sps            FLOAT,
    tangibles       FLOAT, taxassets      FLOAT, taxexp         FLOAT,
    taxliabilities  FLOAT, tbvps          FLOAT, workingcapital FLOAT,
    PRIMARY KEY (ticker, dimension, datekey, reportperiod)
);

CREATE TABLE IF NOT EXISTS metadata (
    "table"         TEXT,
    permaticker     TEXT,
    ticker          TEXT        NOT NULL,
    name            TEXT,
    exchange        TEXT,
    isdelisted      TEXT,
    category        TEXT,
    cusips          TEXT,
    siccode         TEXT,
    sicsector       TEXT,
    sicindustry     TEXT,
    famasector      TEXT,
    famaindustry    TEXT,
    sector          TEXT,
    industry        TEXT,
    scalemarketcap  TEXT,
    scalerevenue    TEXT,
    relatedtickers  TEXT,
    currency        TEXT,
    location        TEXT,
    lastupdated     DATE,
    firstadded      DATE,
    firstpricedate  DATE,
    lastpricedate   DATE,
    firstquarter    DATE,
    lastquarter     DATE,
    secfilings      TEXT,
    companysite     TEXT,
    PRIMARY KEY ("table", permaticker, ticker)
);

CREATE TABLE IF NOT EXISTS fundamental_clean (
    ticker          TEXT        NOT NULL,
    dimension       TEXT,
    calendardate    DATE,
    datekey         DATE        NOT NULL,
    reportperiod    DATE        NOT NULL,
    lastupdated     DATE,
    accoci          FLOAT, assets         FLOAT, assetsavg      FLOAT,
    assetsc         FLOAT, assetsnc       FLOAT, assetturnover  FLOAT,
    bvps            FLOAT, capex          FLOAT, cashneq        FLOAT,
    cashnequsd      FLOAT, cor            FLOAT, consolinc      FLOAT,
    currentratio    FLOAT, de             FLOAT, debt           FLOAT,
    debtc           FLOAT, debtnc         FLOAT, debtusd        FLOAT,
    deferredrev     FLOAT, depamor        FLOAT, deposits       FLOAT,
    divyield        FLOAT, dps            FLOAT, ebit           FLOAT,
    ebitda          FLOAT, ebitdamargin   FLOAT, ebitdausd      FLOAT,
    ebitusd         FLOAT, ebt            FLOAT, eps            FLOAT,
    epsdil          FLOAT, epsusd         FLOAT, equity         FLOAT,
    equityavg       FLOAT, equityusd      FLOAT, ev             FLOAT,
    evebit          FLOAT, evebitda       FLOAT, fcf            FLOAT,
    fcfps           FLOAT, fxusd          FLOAT, gp             FLOAT,
    grossmargin     FLOAT, intangibles    FLOAT, intexp         FLOAT,
    invcap          FLOAT, invcapavg      FLOAT, inventory      FLOAT,
    investments     FLOAT, investmentsc   FLOAT, investmentsnc  FLOAT,
    liabilities     FLOAT, liabilitiesc   FLOAT, liabilitiesnc  FLOAT,
    marketcap       FLOAT, ncf            FLOAT, ncfbus         FLOAT,
    ncfcommon       FLOAT, ncfdebt        FLOAT, ncfdiv         FLOAT,
    ncff            FLOAT, ncfi           FLOAT, ncfinv         FLOAT,
    ncfo            FLOAT, ncfx           FLOAT, netinc         FLOAT,
    netinccmn       FLOAT, netinccmnusd   FLOAT, netincdis      FLOAT,
    netincnci       FLOAT, netmargin      FLOAT, opex           FLOAT,
    opinc           FLOAT, payables       FLOAT, payoutratio    FLOAT,
    pb              FLOAT, pe             FLOAT, pe1            FLOAT,
    ppnenet         FLOAT, prefdivis      FLOAT, price          FLOAT,
    ps              FLOAT, ps1            FLOAT, receivables    FLOAT,
    retearn         FLOAT, revenue        FLOAT, revenueusd     FLOAT,
    rnd             FLOAT, roa            FLOAT, roe            FLOAT,
    roic            FLOAT, ros            FLOAT, sbcomp         FLOAT,
    sgna            FLOAT, sharefactor    FLOAT, sharesbas      FLOAT,
    shareswa        FLOAT, shareswadil    FLOAT, sps            FLOAT,
    tangibles       FLOAT, taxassets      FLOAT, taxexp         FLOAT,
    taxliabilities  FLOAT, tbvps          FLOAT, workingcapital FLOAT,
    PRIMARY KEY (ticker, datekey, reportperiod)
);
"""


def run(cmd, check=True):
    print(f"  $ {cmd}")
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if check and result.returncode != 0:
        print(f"  ERROR: {result.stderr.strip()}")
        sys.exit(1)
    return result


def create_db_and_user():
    """Create the DB and user via the postgres superuser."""
    print("\n--- Creating DB and user (requires local postgres superuser) ---")

    # Connect as superuser to the default 'postgres' database
    try:
        conn = psycopg2.connect(dbname="postgres", host=DB_HOST, port=DB_PORT)
    except Exception:
        # macOS Homebrew installs often use the current OS user as superuser
        import getpass
        conn = psycopg2.connect(dbname="postgres", host=DB_HOST, port=DB_PORT, user=getpass.getuser())

    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()

    # Create user if not exists
    cur.execute(f"SELECT 1 FROM pg_roles WHERE rolname='{DB_USER}'")
    if not cur.fetchone():
        cur.execute(f"CREATE USER {DB_USER} WITH PASSWORD '{DB_PASSWORD}'")
        print(f"  Created user: {DB_USER}")
    else:
        print(f"  User already exists: {DB_USER}")

    # Create database if not exists
    cur.execute(f"SELECT 1 FROM pg_database WHERE datname='{DB_NAME}'")
    if not cur.fetchone():
        cur.execute(f"CREATE DATABASE {DB_NAME} OWNER {DB_USER}")
        print(f"  Created database: {DB_NAME}")
    else:
        print(f"  Database already exists: {DB_NAME}")

    cur.close()
    conn.close()


def create_tables():
    """Create tables using the schema SQL."""
    print("\n--- Creating tables ---")
    try:
        conn = psycopg2.connect(dbname=DB_NAME, host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASSWORD)
    except Exception:
        import getpass
        conn = psycopg2.connect(dbname=DB_NAME, host=DB_HOST, port=DB_PORT, user=getpass.getuser())

    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()
    cur.execute(SCHEMA_SQL)
    cur.close()
    conn.close()

    for table in ("equity_raw", "fundamental_raw", "metadata", "fundamental_clean"):
        print(f"  OK  {table}")


def print_env_instructions():
    print(f"""
--- Done! Set these env vars before running live trading scripts ---

export SIFDB={DB_NAME}
export SIFHOST={DB_HOST}
export SIFPORT={DB_PORT}
export SIFUSER={DB_USER}
export SIFSECRET={DB_PASSWORD}

Or add them to your shell profile (~/.zshrc) to make them permanent.
""")


if __name__ == "__main__":
    print("=" * 60)
    print("Live Trading DB Setup")
    print("=" * 60)
    create_db_and_user()
    create_tables()
    print_env_instructions()
