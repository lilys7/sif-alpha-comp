"""
IAM Pipeline
=============
End-to-end pipeline: load SVB data -> compute features -> detect regimes
-> build composite IAM -> save outputs.

Usage
-----
    python pipeline.py              # run full pipeline
    python pipeline.py --plot       # run pipeline + generate all plots
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from components import compute_all_components
from config import Config

CFG = Config()


# ── Data Loading ───────────────────────────────────────────────────────

def load_svb_features(path: str | Path | None = None) -> pd.DataFrame:
    """Load SVB features CSV and standardize types."""
    if path is None:
        path = Path(__file__).parent / "SVB_features.csv"
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)

    # Coerce numerics
    numeric_cols = [
        "price", "ret", "vol_shares", "dollar_vol", "mkt_cap",
        "qspread", "qspread_pct", "amihud", "amihud20",
        "cs_spread", "cs_spread20", "abn_volume", "vol20",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Drop rows with no price (delisting tail)
    df = df.dropna(subset=["price"]).reset_index(drop=True)
    return df


# ── Regime Detection ───────────────────────────────────────────────────

def detect_regimes(df: pd.DataFrame, vol_col: str = "rvol_20d",
                   n_regimes: int = 3) -> pd.Series:
    """
    Simple quantile-based volatility regime classification.

    Returns
    -------
    pd.Series of {1: 'low_vol', 2: 'normal', 3: 'high_vol'}
    """
    vol = df[vol_col].dropna()
    thresholds = vol.quantile([1 / 3, 2 / 3])
    labels = pd.Series("normal", index=df.index)
    labels[df[vol_col] <= thresholds.iloc[0]] = "low_vol"
    labels[df[vol_col] >= thresholds.iloc[1]] = "high_vol"
    labels[df[vol_col].isna()] = np.nan
    return labels


def detect_structural_breaks(series: pd.Series,
                             window: int = 20) -> pd.DataFrame:
    """
    CUSUM-based structural break detection.

    Returns DataFrame with CUSUM statistic and breach flags.
    """
    s = series.dropna()
    mu = s.expanding(min_periods=window).mean()
    sigma = s.expanding(min_periods=window).std()

    cusum_pos = pd.Series(0.0, index=s.index)
    cusum_neg = pd.Series(0.0, index=s.index)

    for i in range(1, len(s)):
        z = (s.iloc[i] - mu.iloc[i]) / (sigma.iloc[i] + 1e-12)
        cusum_pos.iloc[i] = max(0, cusum_pos.iloc[i - 1] + z - 0.5)
        cusum_neg.iloc[i] = max(0, cusum_neg.iloc[i - 1] - z - 0.5)

    threshold = 4.0  # standard CUSUM threshold
    result = pd.DataFrame({
        "cusum_pos": cusum_pos,
        "cusum_neg": cusum_neg,
        "break_up": cusum_pos > threshold,
        "break_down": cusum_neg > threshold,
    }, index=s.index)

    return result


# ── Monthly Aggregation ────────────────────────────────────────────────

def monthly_aggregation(df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate daily IAM components to monthly frequency.

    Uses median for spread/illiquidity (robust), mean for returns,
    and last for composite scores.
    """
    df = df.set_index("date").copy()

    agg_rules = {
        "ret": "sum",
        "price": "last",
        "dollar_vol": "mean",
        "mkt_cap": "last",
        "amihud_20d": "median",
        "qspread_pct": "median",
        "cs_spread_20d": "median",
        "roll_spread": "median",
        "rvol_20d": "last",
        "kyle_lambda": "median",
        "abn_vol": "median",
        "iam_composite": "last",
        "iam_lite": "last",
    }

    # Only aggregate columns that exist
    agg_rules = {k: v for k, v in agg_rules.items() if k in df.columns}
    monthly = df.resample("ME").agg(agg_rules)
    monthly = monthly.dropna(how="all")
    return monthly.reset_index()


# ── Summary Statistics ─────────────────────────────────────────────────

def summary_statistics(df: pd.DataFrame) -> pd.DataFrame:
    """Compute descriptive statistics for all IAM components."""
    iam_cols = [
        "amihud_daily", "amihud_20d", "qspread_pct", "cs_spread_20d",
        "roll_spread", "abn_vol", "rvol_20d", "vol_of_vol",
        "kyle_lambda", "ret_autocorr", "dvol_zscore",
        "iam_composite", "iam_lite",
    ]
    cols = [c for c in iam_cols if c in df.columns]
    stats = df[cols].describe(percentiles=[0.05, 0.25, 0.5, 0.75, 0.95]).T
    stats["skew"] = df[cols].skew()
    stats["kurtosis"] = df[cols].kurtosis()
    return stats


def regime_comparison(df: pd.DataFrame) -> pd.DataFrame:
    """Compare IAM metrics across volatility regimes."""
    if "regime" not in df.columns:
        return pd.DataFrame()

    iam_cols = [
        "amihud_20d", "qspread_pct", "rvol_20d", "kyle_lambda",
        "abn_vol", "iam_composite", "iam_lite",
    ]
    cols = [c for c in iam_cols if c in df.columns]
    return df.groupby("regime")[cols].median()


# ── Full Pipeline ──────────────────────────────────────────────────────

def run_pipeline(csv_path: str | Path | None = None,
                 save: bool = True) -> dict:
    """
    Execute the full IAM pipeline.

    Returns
    -------
    dict with keys: 'daily', 'monthly', 'stats', 'regimes', 'breaks'
    """
    print("=" * 60)
    print("IAM Pipeline — Silicon Valley Bank Case Study")
    print("=" * 60)

    # 1. Load data
    print("\n[1/6] Loading SVB features...")
    df = load_svb_features(csv_path)
    print(f"      {len(df)} trading days, "
          f"{df['date'].min().date()} to {df['date'].max().date()}")

    # 2. Compute all IAM components
    print("[2/6] Computing IAM components...")
    df = compute_all_components(df)

    # 3. Detect regimes
    print("[3/6] Detecting volatility regimes...")
    df["regime"] = detect_regimes(df)
    regime_counts = df["regime"].value_counts()
    for r, c in regime_counts.items():
        print(f"      {r}: {c} days")

    # 4. Structural break detection on IAM composite
    print("[4/6] Running structural break detection...")
    breaks = None
    if df["iam_composite"].notna().sum() > 40:
        breaks = detect_structural_breaks(df["iam_composite"].dropna())
        n_breaks = (breaks["break_up"] | breaks["break_down"]).sum()
        print(f"      {n_breaks} break points detected")

    # 5. Monthly aggregation
    print("[5/6] Monthly aggregation...")
    monthly = monthly_aggregation(df)
    print(f"      {len(monthly)} months")

    # 6. Summary statistics
    print("[6/6] Computing summary statistics...")
    stats = summary_statistics(df)
    regimes = regime_comparison(df)

    print("\n" + "=" * 60)
    print("SUMMARY STATISTICS")
    print("=" * 60)
    print(stats.to_string())

    if not regimes.empty:
        print("\n" + "=" * 60)
        print("REGIME COMPARISON (medians)")
        print("=" * 60)
        print(regimes.to_string())

    # Save outputs
    if save:
        out_dir = Path(__file__).parent / "data" / "out"
        out_dir.mkdir(parents=True, exist_ok=True)

        df.to_csv(out_dir / "SVB_IAM_daily.csv", index=False)
        monthly.to_csv(out_dir / "SVB_IAM_monthly.csv", index=False)
        stats.to_csv(out_dir / "SVB_IAM_summary_stats.csv")
        if not regimes.empty:
            regimes.to_csv(out_dir / "SVB_IAM_regime_comparison.csv")
        print(f"\nOutputs saved to {out_dir}/")

    return {
        "daily": df,
        "monthly": monthly,
        "stats": stats,
        "regimes": regimes,
        "breaks": breaks,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="IAM Pipeline")
    parser.add_argument("--csv", type=str, default=None,
                        help="Path to SVB_features.csv")
    parser.add_argument("--plot", action="store_true",
                        help="Generate all plots after pipeline")
    args = parser.parse_args()

    results = run_pipeline(csv_path=args.csv)

    if args.plot:
        from plots import generate_all_plots
        generate_all_plots(results["daily"], results["monthly"],
                           results.get("breaks"))
        print("Plots saved to plots/")

    sys.exit(0)
