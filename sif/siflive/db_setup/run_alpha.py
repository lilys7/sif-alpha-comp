"""
Entry point for daily live trading. Edit the two lines below, then run:
    python3 sif/siflive/db_setup/run_alpha.py

GitHub Actions calls this script every weekday at market open.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

os.environ["SIFDB"] = "sif_live"
os.environ["SIFHOST"] = "161.35.136.226"
os.environ["SIFPORT"] = "5432"
os.environ["SIFUSER"] = "live_trader"
os.environ["SIFSECRET"] = "live_trader_pass"

# ============================================================
# CONFIGURE YOUR ALPHA HERE
# ============================================================
from sif.siflive.alphas.cross_sectional_mean_reversion import CrossSectionalMeanReversion

ALPHA = CrossSectionalMeanReversion()
PAPER = True   # ← set to False to trade with real money
# ============================================================

from sif.siflive.runner import run
run(ALPHA, paper=PAPER)
