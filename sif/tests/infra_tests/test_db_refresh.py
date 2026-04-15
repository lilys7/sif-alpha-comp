"""
Quick test script to verify the DB refresh pipeline works end-to-end.
Pulls the last 2 days of data from Sharadar and upserts into the local DB.

Run from the repo root:
    python test_db_refresh.py
"""

import datetime
import time

import psycopg2

from sif.configs.db_config import CONNECTION_PARAMS
from sif.sifinfra.database.load_fundamental_clean import update_fundamental_clean_day
from sif.sifinfra.database.update_table import update_table

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

# How many days back to pull. 2 is the safe default (Sharadar may lag by 1 day).
LOOKBACK_DAYS = 2
last_date = datetime.date.today() - datetime.timedelta(days=LOOKBACK_DAYS)


def check_db_connection():
    print("Checking DB connection...")
    try:
        with psycopg2.connect(**CONNECTION_PARAMS) as cnx:
            with cnx.cursor() as cur:
                cur.execute("SELECT version();")
                version = cur.fetchone()[0]
        print(f"  Connected: {version[:60]}...")
        return True
    except Exception as e:
        print(f"  FAILED: {e}")
        return False


def check_row_counts_before():
    """Snapshot row counts so we can compare after the refresh."""
    counts = {}
    with psycopg2.connect(**CONNECTION_PARAMS) as cnx:
        with cnx.cursor() as cur:
            for table in ("equity_raw", "fundamental_raw", "metadata", "fundamental_clean"):
                cur.execute(f"SELECT COUNT(*) FROM {table};")
                counts[table] = cur.fetchone()[0]
    return counts


def run_step(label, fn, *args):
    print(f"\n--- {label} ---")
    t0 = time.time()
    try:
        fn(*args)
        print(f"  Done in {time.time() - t0:.1f}s")
        return True
    except Exception as e:
        print(f"  FAILED: {e}")
        return False


def main():
    print("=" * 60)
    print(f"DB Refresh Test  |  pulling from {last_date} onward")
    print("=" * 60)

    # 1. Verify connectivity first so we fail fast
    if not check_db_connection():
        print("\nAborting: cannot reach DB.")
        return

    # 2. Snapshot row counts before
    print("\nRow counts BEFORE refresh:")
    before = check_row_counts_before()
    for table, count in before.items():
        print(f"  {table}: {count:,}")

    # 3. Run each refresh step
    results = {}
    results["sep (equity_raw)"] = run_step(
        "Updating SEP → equity_raw", update_table, "sep", last_date
    )
    results["sf1 (fundamental_raw)"] = run_step(
        "Updating SF1 → fundamental_raw", update_table, "sf1", last_date
    )
    results["tickers (metadata)"] = run_step(
        "Updating TICKERS → metadata", update_table, "tickers", last_date
    )
    results["fundamental_clean"] = run_step(
        "Updating fundamental_clean", update_fundamental_clean_day, last_date
    )

    # 4. Snapshot row counts after
    print("\nRow counts AFTER refresh:")
    after = check_row_counts_before()
    for table, count in after.items():
        delta = count - before[table]
        delta_str = f"(+{delta})" if delta >= 0 else f"({delta})"
        print(f"  {table}: {count:,}  {delta_str}")

    # 5. Summary
    print("\n" + "=" * 60)
    print("Results:")
    all_ok = True
    for step, ok in results.items():
        status = "OK" if ok else "FAILED"
        print(f"  {status}  {step}")
        if not ok:
            all_ok = False
    print("=" * 60)
    if all_ok:
        print("All steps passed. DB is up to date.")
    else:
        print("One or more steps failed. Check output above.")


if __name__ == "__main__":
    main()
