"""
One-time script to seed the sif_live database with historical data.

Run this BEFORE setting up the GitHub Actions workflow.
Pulls 3 years of data from Sharadar/Quandl and upserts into sif_live.

Run from repo root:
    python sif/siflive/seed_db.py
"""

import datetime
import io
import os
import time
import zipfile

import requests

# Must be set before importing sif.configs.db_config since CONNECTION_PARAMS
# is evaluated at import time.
os.environ["SIFDB"] = "sif_live"
os.environ["SIFHOST"] = "161.35.136.226"
os.environ["SIFPORT"] = "5432"
os.environ["SIFUSER"] = "live_trader"
os.environ["SIFSECRET"] = "live_trader_pass"

import pandas as pd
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
# Step 1: Seed equity_raw (SEP) — bulk CSV export (API row limit too low)
# ---------------------------------------------------------------------------

def seed_sep():
    print("\n--- Seeding equity_raw (SEP) ---")
    print("  Downloading full SEP table via bulk CSV export...")
    t0 = time.time()

    # Quandl's get_table() hits a row limit for SEP even with paginate=True.
    # Use the bulk export endpoint instead which returns the full table as a zip.
    url = f"https://www.quandl.com/api/v3/datatables/SHARADAR/SEP?qopts.export=true&api_key={sharadar_api_key}"
    zip_path = "/tmp/sep_bulk.zip"
    try:
        print("  Requesting export... (this may take a minute)", flush=True)
        resp = requests.get(url)
        resp.raise_for_status()

        export_info = resp.json()
        file_url = export_info["datatable_bulk_download"]["file"]["link"]

        # Stream zip to disk to avoid OOM
        print("  Downloading zip to disk...", flush=True)
        with requests.get(file_url, stream=True) as r:
            r.raise_for_status()
            with open(zip_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=8 * 1024 * 1024):
                    f.write(chunk)
        zip_mb = os.path.getsize(zip_path) / 1024 / 1024
        print(f"  Download complete ({zip_mb:.1f} MB), processing in chunks...", flush=True)

        total_inserted = total_updated = total_existed = 0
        first_chunk = True
        with zipfile.ZipFile(zip_path) as z:
            print(f"  Zip contents: {z.namelist()}", flush=True)
            csv_name = z.namelist()[0]
            with z.open(csv_name) as f:
                for chunk in pd.read_csv(f, chunksize=50_000):
                    chunk['date'] = pd.to_datetime(chunk['date']).dt.date
                    if first_chunk:
                        print(f"  CSV date range in first chunk: {chunk['date'].min()} → {chunk['date'].max()}", flush=True)
                        first_chunk = False
                    if 'dividends' not in chunk.columns:
                        chunk['dividends'] = 0.0
                    chunk = chunk.dropna(subset=['ticker', 'date'])
                    if chunk.empty:
                        continue
                    ins, upd, ex = upsert_dataframe(chunk, "sep")
                    total_inserted += ins
                    total_updated += upd
                    total_existed += ex
                    print(f"    chunk: inserted {ins:,}, updated {upd:,}, existed {ex:,}", flush=True)

        print(f"  Total -> inserted {total_inserted:,}, updated {total_updated:,}, existed {total_existed:,}")
    except Exception as e:
        print(f"FAILED: {e}")
    finally:
        if os.path.exists(zip_path):
            os.remove(zip_path)

    print(f"  Done in {time.time() - t0:.1f}s")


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
