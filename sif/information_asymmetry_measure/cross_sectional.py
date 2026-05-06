"""
Cross-Sectional IAM Validation
==============================
Tests whether the IAM signal generalizes beyond Silicon Valley Bank by
applying IAM-Lite (OHLCV-only composite) to the broader 2023 banking
crisis universe and a control set of large unstressed banks.

Universe
--------
Stressed (March 2023 banking crisis):
    FRCB  — First Republic Bank   (failed 2023-05-01)
    WAL   — Western Alliance      (heavy stress, survived)
    SIVB  — Silicon Valley Bank   (from local CSV; yfinance lacks data)

Control (large diversified banks, not in the crisis cohort):
    JPM   — JPMorgan Chase
    BAC   — Bank of America
    WFC   — Wells Fargo

Hypothesis
----------
If IAM is a genuine asymmetry detector and not a SVB-specific artifact,
IAM-Lite should be elevated in the 30 trading days before 2023-03-09
(systemic shock day) for the stressed cohort but not for the controls.

Usage
-----
    python cross_sectional.py
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

from pathlib import Path  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yfinance as yf  # noqa: E402
from components import compute_all_components  # noqa: E402
from pipeline import load_svb_features  # noqa: E402
from scipy import stats as sp_stats  # noqa: E402

OUT_DIR = Path(__file__).parent / "data" / "out"
PLOTS_DIR = Path(__file__).parent / "plots"
OUT_DIR.mkdir(parents=True, exist_ok=True)
PLOTS_DIR.mkdir(parents=True, exist_ok=True)

UNIVERSE: list[dict] = [
    {"ticker": "SIVB", "name": "Silicon Valley Bank", "role": "stressed", "source": "csv"},
    {"ticker": "FRCB", "name": "First Republic Bank", "role": "stressed", "source": "yf"},
    {"ticker": "WAL",  "name": "Western Alliance",    "role": "stressed", "source": "yf"},
    {"ticker": "JPM",  "name": "JPMorgan Chase",      "role": "control",  "source": "yf"},
    {"ticker": "BAC",  "name": "Bank of America",     "role": "control",  "source": "yf"},
    {"ticker": "WFC",  "name": "Wells Fargo",         "role": "control",  "source": "yf"},
]

START = "2022-01-01"
END = "2023-06-30"
SYSTEMIC_EVENT = pd.Timestamp("2023-03-09")  # bank-run day
PRE_WINDOW_DAYS = 30
BASELINE_DAYS = 180


# ── Data adapters ──────────────────────────────────────────────────────

def _yf_to_features(ticker: str) -> pd.DataFrame:
    """
    Pull OHLCV from yfinance and reshape into the schema that
    `components.compute_all_components` expects.

    IAM-Lite only needs amihud_20d, rvol_20d, abn_vol, roll_spread —
    all derivable from OHLCV. We leave qspread_pct/cs_spread as NaN;
    `composite_iam` fills missing components with the rolling mean (0
    after z-scoring), so iam_composite degrades gracefully into iam_lite
    territory without crashing.
    """
    raw = yf.download(ticker, start=START, end=END, progress=False, auto_adjust=False)
    if raw.empty:
        raise RuntimeError(f"yfinance returned no data for {ticker}")
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)

    df = pd.DataFrame({
        "date": raw.index,
        "price": raw["Close"].values,
        "high":  raw["High"].values,
        "low":   raw["Low"].values,
        "vol_shares": raw["Volume"].values.astype(float),
    })
    df["ret"] = df["price"].pct_change()
    df["dollar_vol"] = df["price"] * df["vol_shares"]
    # IAM-Lite ignores mkt_cap; placeholder keeps log_turnover from blowing up.
    df["mkt_cap"] = df["price"] * 1e6
    df["qspread"] = np.nan
    df["qspread_pct"] = np.nan
    df["cs_spread"] = np.nan
    return df.dropna(subset=["price", "ret"]).reset_index(drop=True)


def load_universe() -> dict[str, pd.DataFrame]:
    """Load each ticker, compute IAM components, return {ticker: daily_df}."""
    panels: dict[str, pd.DataFrame] = {}
    for entry in UNIVERSE:
        tk = entry["ticker"]
        try:
            if entry["source"] == "csv":
                df = load_svb_features()
            else:
                df = _yf_to_features(tk)
            df = compute_all_components(df)
            df["ticker"] = tk
            df["role"] = entry["role"]
            df["name"] = entry["name"]
            panels[tk] = df
            print(f"  {tk:>5}  {entry['role']:<8}  {len(df):>4} days  "
                  f"{df['date'].min().date()} → {df['date'].max().date()}")
        except Exception as e:
            print(f"  {tk:>5}  FAILED: {e}")
    return panels


# ── Pre-event elevation test ───────────────────────────────────────────

def pre_event_elevation(
    df: pd.DataFrame,
    signal: str = "iam_lite",
    event: pd.Timestamp = SYSTEMIC_EVENT,
    pre_days: int = PRE_WINDOW_DAYS,
    base_days: int = BASELINE_DAYS,
) -> dict:
    """
    Welch's t-test comparing the `pre_days` trading days immediately
    before `event` against the `base_days` trading days that precede the
    pre-window. Returns medians, the test statistic, and p-value.
    """
    s = df.set_index("date")[signal].dropna()
    if len(s) < pre_days + 30:
        return {"signal": signal, "n_pre": 0, "n_base": 0,
                "pre_median": np.nan, "base_median": np.nan,
                "t_stat": np.nan, "p_value": np.nan, "elevated": False}

    pre = s[(s.index < event) & (s.index >= event - pd.Timedelta(days=pre_days * 2))].tail(pre_days)
    pre_start = pre.index.min() if len(pre) else event
    base = s[s.index < pre_start].tail(base_days)

    if len(pre) < 5 or len(base) < 20:
        return {"signal": signal, "n_pre": len(pre), "n_base": len(base),
                "pre_median": np.nan, "base_median": np.nan,
                "t_stat": np.nan, "p_value": np.nan, "elevated": False}

    t_stat, p_val = sp_stats.ttest_ind(pre.values, base.values, equal_var=False)
    return {
        "signal": signal,
        "n_pre": len(pre),
        "n_base": len(base),
        "pre_median": float(pre.median()),
        "base_median": float(base.median()),
        "t_stat": float(t_stat),
        "p_value": float(p_val),
        "elevated": (t_stat > 0) and (p_val < 0.05),
    }


RAW_SIGNALS = ["amihud_20d", "rvol_20d", "abn_vol", "roll_spread"]
COMPOSITE_SIGNALS = ["iam_lite", "iam_composite"]


def build_summary(panels: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for tk, df in panels.items():
        meta = next(u for u in UNIVERSE if u["ticker"] == tk)
        for sig in RAW_SIGNALS + COMPOSITE_SIGNALS:
            if sig not in df.columns:
                continue
            res = pre_event_elevation(df, signal=sig)
            rows.append({
                "ticker": tk,
                "name": meta["name"],
                "role": meta["role"],
                **res,
            })
    return pd.DataFrame(rows)


def cross_section_score(summary: pd.DataFrame) -> pd.DataFrame:
    """
    Per-ticker score: average t-statistic across raw stress components
    (amihud, rvol, abn_vol, roll_spread). Each t-stat already standardizes
    the pre-event vs baseline difference, so it handles components like
    roll_spread whose baseline median can be ~0 without blowing up.

    Higher t-stat = pre-event distribution shifted higher than baseline.
    """
    sub = summary[summary["signal"].isin(RAW_SIGNALS)].copy()
    pivot = sub.pivot_table(
        index=["ticker", "role"], columns="signal",
        values="t_stat", aggfunc="first",
    ).reset_index()
    pivot["mean_t_stat"] = pivot[RAW_SIGNALS].mean(axis=1)
    pivot = pivot.sort_values(
        ["role", "mean_t_stat"], ascending=[True, False]
    )
    return pivot


# ── Plot ───────────────────────────────────────────────────────────────

def plot_cross_section(panels: dict[str, pd.DataFrame], path: Path) -> None:
    """
    Stack two rows: stressed cohort on top, control cohort on bottom.
    Plots IAM-Lite over time with the systemic event date marked.
    """
    stressed = [u for u in UNIVERSE if u["role"] == "stressed"]
    control = [u for u in UNIVERSE if u["role"] == "control"]

    fig, axes = plt.subplots(2, 1, figsize=(13, 8), sharex=True)

    for ax, cohort, title in [
        (axes[0], stressed, "Stressed cohort (2023 banking crisis)"),
        (axes[1], control,  "Control cohort (large diversified banks)"),
    ]:
        for u in cohort:
            df = panels.get(u["ticker"])
            if df is None or "iam_lite" not in df.columns:
                continue
            ax.plot(df["date"], df["iam_lite"], label=f"{u['ticker']} — {u['name']}",
                    linewidth=1.4, alpha=0.85)
        ax.axvline(SYSTEMIC_EVENT, color="red", linestyle="--",
                   alpha=0.7, label="2023-03-09 SVB bank run")
        ax.axhline(0, color="black", linewidth=0.5, alpha=0.3)
        ax.set_title(title, fontsize=12, fontweight="bold")
        ax.set_ylabel("IAM-Lite (z-score composite)")
        ax.legend(loc="upper left", fontsize=9)
        ax.grid(True, alpha=0.25)

    axes[1].set_xlabel("Date")
    fig.suptitle("Cross-Sectional Validation: IAM-Lite Across Banking Universe",
                 fontsize=14, fontweight="bold")
    fig.tight_layout()
    fig.savefig(path, dpi=140, bbox_inches="tight")
    plt.close(fig)


def plot_pre_event_bars(score: pd.DataFrame, path: Path) -> None:
    """
    Stacked bar chart of per-component t-stats per ticker, sorted by
    cohort then by mean t-stat. Stressed cohort should sit above (less
    negative than) control cohort across the board.
    """
    if score.empty:
        return

    s = score.sort_values(["role", "mean_t_stat"], ascending=[True, False])

    fig, ax = plt.subplots(figsize=(11, 5.5))
    x = np.arange(len(s))
    width = 0.18
    palette = {"amihud_20d": "#c0392b", "rvol_20d": "#e67e22",
               "abn_vol": "#16a085", "roll_spread": "#8e44ad"}
    for i, sig in enumerate(RAW_SIGNALS):
        ax.bar(x + (i - 1.5) * width, s[sig], width,
               label=sig, color=palette[sig], alpha=0.85)

    ax.scatter(x, s["mean_t_stat"], color="black", s=60, zorder=5,
               label="mean (composite)")

    ax.axhline(0, color="black", linewidth=0.5)
    ax.set_xticks(x)
    labels = [f"{t}\n({r})" for t, r in zip(s["ticker"], s["role"])]
    ax.set_xticklabels(labels)
    ax.set_ylabel("Welch t-statistic\n(30d pre-event vs 180d baseline)")
    ax.set_title("Cross-Sectional IAM Differential: Stressed Cohort Decompresses Less\n"
                 "(less-negative t-stat → persistent pre-event stress)")
    ax.legend(loc="lower right", fontsize=9)
    ax.grid(True, alpha=0.25, axis="y")

    # Vertical separator between cohorts
    n_stressed = (s["role"] == "stressed").sum()
    if 0 < n_stressed < len(s):
        ax.axvline(n_stressed - 0.5, color="gray", linestyle=":", alpha=0.6)

    fig.tight_layout()
    fig.savefig(path, dpi=140, bbox_inches="tight")
    plt.close(fig)


# ── Main ───────────────────────────────────────────────────────────────

def main() -> None:
    print("=" * 70)
    print("  CROSS-SECTIONAL IAM VALIDATION")
    print("  Stressed vs Control banking universe — 2022 → 2023-06")
    print("=" * 70)

    print("\n[1/4] Loading universe...")
    panels = load_universe()
    if not panels:
        raise SystemExit("No tickers loaded")

    print("\n[2/4] Computing pre-event elevation tests...")
    summary = build_summary(panels)
    summary_path = OUT_DIR / "cross_sectional_summary.csv"
    summary.to_csv(summary_path, index=False)
    print(f"      saved {summary_path.relative_to(Path(__file__).parent)}")

    print("\n[3/4] Generating plots...")
    score = cross_section_score(summary)
    plot_cross_section(panels, PLOTS_DIR / "cross_sectional_panel.png")
    plot_pre_event_bars(score, PLOTS_DIR / "cross_sectional_pre_event.png")
    print("      saved plots/cross_sectional_panel.png")
    print("      saved plots/cross_sectional_pre_event.png")

    print("\n[4/4] Headline results — raw stress components")
    print("      (Welch t-stat, 30d pre-event vs 180d baseline)")
    print("      Higher t-stat → pre-event values higher than baseline → stress")
    print()
    score_path = OUT_DIR / "cross_sectional_score.csv"
    score.to_csv(score_path, index=False)
    print(score.to_string(index=False, float_format=lambda x: f"{x:>7.2f}"))
    print()

    stressed_mean = score[score["role"] == "stressed"]["mean_t_stat"].mean()
    control_mean = score[score["role"] == "control"]["mean_t_stat"].mean()
    print(f"  Stressed cohort mean t-stat: {stressed_mean:>6.2f}")
    print(f"  Control  cohort mean t-stat: {control_mean:>6.2f}")
    print(f"  Differential:                {stressed_mean - control_mean:>6.2f}")
    print(f"\n  Saved: {score_path.relative_to(Path(__file__).parent)}")
    print()


if __name__ == "__main__":
    main()
