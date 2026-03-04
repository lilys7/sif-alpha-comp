#!/usr/bin/env python3
"""
Full IAM Analysis — Silicon Valley Bank
========================================
Master script that runs the complete analysis pipeline:
  1. Load and compute all IAM features
  2. Detect volatility regimes and structural breaks
  3. Run event study around SVB collapse
  4. Evaluate signal predictive power
  5. Generate all publication-quality plots
  6. Save outputs to data/out/

Usage:
    python run_analysis.py
"""

import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=FutureWarning)

# Ensure we can import local modules
sys.path.insert(0, str(Path(__file__).parent))

from backtests import run_signal_evaluation  # noqa: E402
from events import run_event_study  # noqa: E402
from pipeline import run_pipeline  # noqa: E402
from plots import generate_all_plots  # noqa: E402


def main():
    print("=" * 70)
    print("  INFORMATION ASYMMETRY MEASURE (IAM)")
    print("  Silicon Valley Bank — Case Study")
    print("  Jan 2022 – Mar 2023")
    print("=" * 70)

    # ── Phase 1: Pipeline ──────────────────────────────────────────
    results = run_pipeline()
    daily = results["daily"]
    monthly = results["monthly"]
    breaks = results.get("breaks")

    # ── Phase 2: Event Study ───────────────────────────────────────
    event_results = run_event_study(daily)

    # ── Phase 3: Signal Evaluation ─────────────────────────────────
    signal_results = run_signal_evaluation(daily)

    # ── Phase 4: Plots ─────────────────────────────────────────────
    generate_all_plots(daily, monthly, breaks, event_results)

    # ── Summary ────────────────────────────────────────────────────
    out_dir = Path(__file__).parent / "data" / "out"
    print("\n" + "=" * 70)
    print("  ANALYSIS COMPLETE")
    print("=" * 70)
    print(f"\n  Outputs saved to: {out_dir}/")
    print(f"  Plots saved to:   {Path(__file__).parent / 'plots'}/")
    print(f"\n  Daily observations: {len(daily)}")
    print(f"  Monthly periods:    {len(monthly)}")
    print(
        f"  IAM components:     "
        f"{sum(1 for c in daily.columns if 'iam' in c.lower())}"
    )

    # Key findings summary
    if not event_results["early_warnings"].empty:
        ew = event_results["early_warnings"]
        n_sig = ew["significant_5pct"].sum()
        print(
            f"\n  Early warning signals elevated pre-crisis: "
            f"{n_sig}/{len(ew)}"
        )

    if "iam_composite" in signal_results.get("granger", {}):
        gc = signal_results["granger"]["iam_composite"]
        if gc["granger_causes"].any():
            lags = gc[gc["granger_causes"]]["lag"].tolist()
            print(
                f"  IAM Granger-causes returns at lag(s): {lags}"
            )

    print()


if __name__ == "__main__":
    main()
