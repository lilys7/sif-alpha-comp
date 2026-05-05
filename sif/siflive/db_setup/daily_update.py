"""
Daily incremental update for sif_live database.
Fetches yesterday's data from Sharadar and upserts into all four tables.

Run from repo root:
    python3 sif/siflive/db_setup/daily_update.py
"""

import datetime
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

os.environ["SIFDB"] = "sif_live"
os.environ["SIFHOST"] = "161.35.136.226"
os.environ["SIFPORT"] = "5432"
os.environ["SIFUSER"] = "live_trader"
os.environ["SIFSECRET"] = "live_trader_pass"

from sif.sifinfra.database.update_table import update_table
from sif.sifinfra.database.load_fundamental_clean import update_fundamental_clean_day

yesterday = datetime.date.today() - datetime.timedelta(days=1)

print("=" * 60)
print(f"Daily update for sif_live  |  {yesterday}")
print("=" * 60)

overall_start = time.time()

for table in ("sep", "sf1", "tickers"):
    print(f"\nUpdating {table}...")
    t0 = time.time()
    try:
        update_table(table, yesterday)
        print(f"  Done in {time.time() - t0:.1f}s")
    except Exception as e:
        print(f"  FAILED: {e}")

print("\nUpdating fundamental_clean...")
t0 = time.time()
try:
    update_fundamental_clean_day(yesterday)
    print(f"  Done in {time.time() - t0:.1f}s")
except Exception as e:
    print(f"  FAILED: {e}")

print(f"\nTotal time: {(time.time() - overall_start) / 60:.1f} minutes")
print("=" * 60)
