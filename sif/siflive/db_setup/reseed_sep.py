"""
Re-run only the SEP and fundamental_clean seeding steps.
Run from repo root:
    python3 sif/siflive/db_setup/reseed_sep.py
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

from sif.siflive.db_setup.seed_db import seed_sep, seed_fundamental_clean

overall_start = time.time()
seed_sep()
seed_fundamental_clean()
print(f"\nTotal time: {(time.time() - overall_start) / 60:.1f} minutes")
