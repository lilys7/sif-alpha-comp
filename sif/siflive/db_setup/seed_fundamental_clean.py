"""
Seed fundamental_clean from all data in fundamental_raw.
Run this after fundamental_raw is fully loaded.

Run from repo root:
    python3 sif/siflive/db_setup/seed_fundamental_clean.py
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

os.environ["SIFDB"] = "sif_live"
os.environ["SIFHOST"] = "161.35.136.226"
os.environ["SIFPORT"] = "5432"
os.environ["SIFUSER"] = "live_trader"
os.environ["SIFSECRET"] = "live_trader_pass"

from sif.sifinfra.database.load_fundamental_clean import process_all_data, add_to_database

t0 = time.time()
print("--- Seeding fundamental_clean ---")
data = process_all_data()
add_to_database(data)
print(f"Done in {(time.time() - t0) / 60:.1f} minutes")
