"""
One-time script to seed the sif_live database with historical data.

Run this BEFORE setting up the GitHub Actions workflow.
Pulls 3 years of data from Sharadar/Quandl and upserts into sif_live.

Run from repo root:
    python sif/siflive/seed_db.py
"""

import datetime
import os
import time

# Must be set before importing sif.configs.db_config since CONNECTION_PARAMS
# is evaluated at import time.
os.environ["SIFDB"] = "sif_live"
os.environ["SIFHOST"] = "161.35.136.226"
os.environ["SIFPORT"] = "5432"
os.environ["SIFUSER"] = "live_trader"
os.environ["SIFSECRET"] = "live_trader_pass"

import psycopg2
import quandl

from sif.configs.db_config import CONNECTION_PARAMS, sharadar_api_key, table_info


def create_upsert_template(table_name, columns, prime_key):
    part1 = "INSERT INTO %s" % table_name
    part2 = "(" + ",".join(columns) + ")"
    part3 = "VALUES"
    part4 = "(" + ",".join(["%s" for i in range(len(columns))]) + ")"
    part5 = "ON CONFLICT (%s) DO UPDATE SET" % ",".join(prime_key)
    part6 = ','.join(f"{col}=EXCLUDED.{col}" for col in columns if col not in prime_key)
    return " ".join([part1, part2, part3, part4, part5, part6]) + ";"

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

quandl.ApiConfig.api_key = sharadar_api_key

YEARS_OF_HISTORY = 3
START_DATE = datetime.date.today() - datetime.timedelta(days=365 * YEARS_OF_HISTORY)
END_DATE = datetime.date.today() - datetime.timedelta(days=1)

print("=" * 60)
print(f"Seeding sif_live  |  {START_DATE} → {END_DATE}")
print(f"DB: {CONNECTION_PARAMS['host']}:{CONNECTION_PARAMS['port']}/{CONNECTION_PARAMS['database']}")
print("=" * 60)


# ---------------------------------------------------------------------------
# Core upsert helper
# ---------------------------------------------------------------------------

def upsert_dataframe(df, table_name_key):
    """Upsert a dataframe into the DB table for the given table_name_key."""
    columns = table_info[table_name_key]["columns"]
    prime_key = table_info[table_name_key]["prime_keys"]
    db_table = table_info[table_name_key]["table_name"]

    # Reorder columns to match expected schema
    df = df[[c.strip('"') for c in columns]]
    df = df.replace({float('nan'): None})

    sql = create_upsert_template(db_table, columns, prime_key)

    with psycopg2.connect(**CONNECTION_PARAMS) as cnx:
        cur = cnx.cursor()
        inserted = 0
        updated = 0
        existed = 0
        for row in df.values:
            cur.execute(sql, tuple(row))
            if cur.rowcount == 0:
                existed += 1
            elif cur.rowcount == 1:
                inserted += 1
            elif cur.rowcount == 2:
                updated += 1
        cnx.commit()
    return inserted, updated, existed


# ---------------------------------------------------------------------------
# Step 1: Seed equity_raw (SEP) — pull year by year to manage memory
# ---------------------------------------------------------------------------

def seed_sep():
    print("\n--- Seeding equity_raw (SEP) ---")
    print(f"  Pulling {YEARS_OF_HISTORY} years in yearly chunks...")
    t0 = time.time()
    total_inserted = 0

    # Pull year by year to avoid huge memory usage (SEP has millions of rows)
    year_start = START_DATE
    while year_start < END_DATE:
        year_end = min(year_start + datetime.timedelta(days=365), END_DATE)
        print(f"  Fetching {year_start} → {year_end}...", end=" ", flush=True)
        try:
            df = quandl.get_table(
                'SHARADAR/SEP',
                date={'gte': str(year_start), 'lte': str(year_end)},
                paginate=True
            )
            print(f"{len(df):,} rows", end=" → ", flush=True)
            if len(df) > 0:
                inserted, updated, existed = upsert_dataframe(df, "sep")
                print(f"inserted {inserted:,}, updated {updated:,}, existed {existed:,}")
                total_inserted += inserted
            else:
                print("no data")
        except Exception as e:
            print(f"FAILED: {e}")
        year_start = year_end + datetime.timedelta(days=1)

    print(f"  Done in {time.time() - t0:.1f}s  |  total inserted: {total_inserted:,}")


# ---------------------------------------------------------------------------
# Step 2: Seed fundamental_raw (SF1)
# ---------------------------------------------------------------------------

def seed_sf1():
    print("\n--- Seeding fundamental_raw (SF1) ---")
    t0 = time.time()
    print(f"  Fetching {START_DATE} → {END_DATE}...", end=" ", flush=True)
    try:
        df = quandl.get_table(
            'SHARADAR/SF1',
            datekey={'gte': str(START_DATE), 'lte': str(END_DATE)},
            dimension='ARQ',
            paginate=True
        )
        print(f"{len(df):,} rows", end=" → ", flush=True)
        if len(df) > 0:
            inserted, updated, existed = upsert_dataframe(df, "sf1")
            print(f"inserted {inserted:,}, updated {updated:,}, existed {existed:,}")
        else:
            print("no data")
    except Exception as e:
        print(f"FAILED: {e}")
    print(f"  Done in {time.time() - t0:.1f}s")


# ---------------------------------------------------------------------------
# Step 3: Seed metadata (TICKERS) — pull everything, no date filter
# ---------------------------------------------------------------------------

def seed_tickers():
    print("\n--- Seeding metadata (TICKERS) ---")
    t0 = time.time()
    print("  Fetching all tickers...", end=" ", flush=True)
    try:
        df = quandl.get_table('SHARADAR/TICKERS', paginate=True)
        print(f"{len(df):,} rows", end=" → ", flush=True)
        if len(df) > 0:
            inserted, updated, existed = upsert_dataframe(df, "tickers")
            print(f"inserted {inserted:,}, updated {updated:,}, existed {existed:,}")
        else:
            print("no data")
    except Exception as e:
        print(f"FAILED: {e}")
    print(f"  Done in {time.time() - t0:.1f}s")


# ---------------------------------------------------------------------------
# Step 4: Seed fundamental_clean — process all tickers in fundamental_raw
# ---------------------------------------------------------------------------

def seed_fundamental_clean():
    print("\n--- Seeding fundamental_clean ---")
    t0 = time.time()
    # Import here (not at top level) to avoid data_utils querying table_meta at import time
    from sif.sifinfra.database.load_fundamental_clean import update_fundamental_clean_day
    # Use a very old date so all tickers in fundamental_raw get processed
    old_date = datetime.date(2000, 1, 1)
    try:
        update_fundamental_clean_day(old_date)
        print(f"  Done in {time.time() - t0:.1f}s")
    except Exception as e:
        print(f"  FAILED: {e}")


# ---------------------------------------------------------------------------
# Row count check
# ---------------------------------------------------------------------------

def print_row_counts():
    with psycopg2.connect(**CONNECTION_PARAMS) as cnx:
        with cnx.cursor() as cur:
            for table in ("equity_raw", "fundamental_raw", "metadata", "fundamental_clean"):
                cur.execute(f"SELECT COUNT(*) FROM {table};")
                count = cur.fetchone()[0]
                print(f"  {table}: {count:,}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    overall_start = time.time()

    seed_tickers()
    seed_sf1()
    seed_sep()
    seed_fundamental_clean()

    print("\n" + "=" * 60)
    print("Row counts in sif_live:")
    print_row_counts()
    print(f"\nTotal time: {(time.time() - overall_start) / 60:.1f} minutes")
    print("=" * 60)
