"""
Event Study Framework
=====================
Event-window analysis around the SVB collapse. Computes cumulative
abnormal returns (CAR), pre/post regime statistics, and lead-lag
analysis of IAM signals vs. price.

Key dates (from config):
    2023-03-08: SVB announced $1.8B loss + capital raise
    2023-03-09: Bank run / mass depositor withdrawal
    2023-03-10: FDIC takeover / delisting
"""

import numpy as np
import pandas as pd
from config import Config
from scipy import stats as sp_stats

CFG = Config()


# ── Event Windows ──────────────────────────────────────────────────────

def define_windows(
    df: pd.DataFrame, event_date: str = "2023-03-08"
) -> dict[str, pd.DataFrame]:
    """
    Split the data into pre-event, event, and post-event windows.

    Returns dict with keys:
        'full', 'pre_90d', 'pre_30d', 'pre_10d', 'event_week', 'post'
    """
    evt = pd.Timestamp(event_date)
    windows = {
        "full": df,
        "pre_180d": df[
            (df["date"] >= evt - pd.Timedelta(days=270))
            & (df["date"] < evt - pd.Timedelta(days=90))
        ],
        "pre_90d": df[
            (df["date"] >= evt - pd.Timedelta(days=135))
            & (df["date"] < evt - pd.Timedelta(days=45))
        ],
        "pre_30d": df[
            (df["date"] >= evt - pd.Timedelta(days=45))
            & (df["date"] < evt)
        ],
        "pre_10d": df[
            (df["date"] >= evt - pd.Timedelta(days=15))
            & (df["date"] < evt)
        ],
        "event_week": df[
            (df["date"] >= evt)
            & (df["date"] <= evt + pd.Timedelta(days=5))
        ],
    }
    return windows


def cumulative_abnormal_return(
    df: pd.DataFrame,
    estimation_end: str = "2023-01-01",
    event_start: str = "2023-02-01",
    event_end: str = "2023-03-10",
) -> pd.DataFrame:
    """
    Compute CAR using market-model residuals.

    Since we only have SVB (no market benchmark in CSV), we use
    mean-adjusted returns: abnormal_ret = ret - E[ret] from estimation
    window.
    """
    est_end = pd.Timestamp(estimation_end)
    evt_start = pd.Timestamp(event_start)
    evt_end = pd.Timestamp(event_end)

    # Estimation window: all data before estimation_end
    est = df[df["date"] < est_end]["ret"].dropna()
    mu_est = est.mean()
    sigma_est = est.std()

    # Event window
    event = df[
        (df["date"] >= evt_start) & (df["date"] <= evt_end)
    ].copy()
    event["abnormal_ret"] = event["ret"] - mu_est
    event["car"] = event["abnormal_ret"].cumsum()

    # Test statistic: CAR / (sigma * sqrt(T))
    T = len(event)
    if T > 0 and sigma_est > 0:
        event["car_tstat"] = event["car"] / (sigma_est * np.sqrt(T))
    else:
        event["car_tstat"] = np.nan

    return event[["date", "ret", "abnormal_ret", "car", "car_tstat"]]


# ── Pre-Crisis Signal Detection ────────────────────────────────────────

def early_warning_analysis(
    df: pd.DataFrame,
    signal_cols: list[str] | None = None,
    event_date: str = "2023-03-08",
) -> pd.DataFrame:
    """
    Test whether IAM signals showed statistically significant elevation
    in the weeks before the crisis vs. the baseline period.

    For each signal, compares the pre-30d window to the pre-180d baseline
    using a Welch t-test.
    """
    if signal_cols is None:
        signal_cols = [
            "amihud_20d", "qspread_pct", "cs_spread_20d", "rvol_20d",
            "kyle_lambda", "abn_vol", "iam_composite", "iam_lite",
        ]
    signal_cols = [c for c in signal_cols if c in df.columns]

    windows = define_windows(df, event_date)
    baseline = windows["pre_180d"]
    pre_crisis = windows["pre_30d"]

    results = []
    for col in signal_cols:
        base_vals = baseline[col].dropna()
        pre_vals = pre_crisis[col].dropna()

        if len(base_vals) < 5 or len(pre_vals) < 5:
            continue

        t_stat, p_val = sp_stats.ttest_ind(
            pre_vals, base_vals, equal_var=False
        )
        pooled_std = np.sqrt(
            (pre_vals.std() ** 2 + base_vals.std() ** 2) / 2
        )
        cohen_d = (pre_vals.mean() - base_vals.mean()) / pooled_std

        results.append({
            "signal": col,
            "baseline_mean": base_vals.mean(),
            "baseline_std": base_vals.std(),
            "pre_crisis_mean": pre_vals.mean(),
            "pre_crisis_std": pre_vals.std(),
            "pct_change": (
                (pre_vals.mean() - base_vals.mean())
                / (abs(base_vals.mean()) + 1e-12) * 100
            ),
            "t_stat": t_stat,
            "p_value": p_val,
            "cohen_d": cohen_d,
            "significant_5pct": p_val < 0.05,
        })

    return pd.DataFrame(results)


def lead_lag_analysis(
    df: pd.DataFrame,
    signal_col: str = "iam_composite",
    target_col: str = "ret",
    max_lag: int = 10,
) -> pd.DataFrame:
    """
    Compute cross-correlation between IAM signal and future returns.

    Tests whether IAM leads price movements (negative lags = signal
    leads).
    """
    signal = df[signal_col].dropna()
    target = df[target_col].dropna()
    common = signal.index.intersection(target.index)

    results = []
    for lag in range(-max_lag, max_lag + 1):
        if lag >= 0:
            s = signal.loc[common[:-lag]] if lag > 0 else signal.loc[common]
            t = target.loc[common[lag:]] if lag > 0 else target.loc[common]
        else:
            s = signal.loc[common[-lag:]]
            t = target.loc[common[:lag]]

        min_len = min(len(s), len(t))
        if min_len < 10:
            continue

        corr = np.corrcoef(s.values[:min_len], t.values[:min_len])[0, 1]
        results.append({
            "lag": lag,
            "correlation": corr,
            "abs_correlation": abs(corr),
            "interpretation": (
                "signal leads" if lag > 0 else
                "contemporaneous" if lag == 0 else
                "signal lags"
            ),
        })

    return pd.DataFrame(results)


# ── Regime Transition Analysis ─────────────────────────────────────────

def regime_transition_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """Compute transition probabilities between volatility regimes."""
    if "regime" not in df.columns:
        return pd.DataFrame()

    regimes = df["regime"].dropna()
    transitions = pd.crosstab(
        regimes.iloc[:-1].values,
        regimes.iloc[1:].values,
        normalize="index",
    )
    transitions.index.name = "from"
    transitions.columns.name = "to"
    return transitions


def crisis_timeline(df: pd.DataFrame) -> pd.DataFrame:
    """Build a day-by-day timeline of the crisis period."""
    collapse = [pd.Timestamp(d) for d in CFG.collapse_dates]
    start = collapse[0] - pd.Timedelta(days=30)
    end = collapse[-1] + pd.Timedelta(days=3)

    timeline = df[(df["date"] >= start) & (df["date"] <= end)].copy()

    # Add event markers
    timeline["event"] = ""
    for i, d in enumerate(collapse):
        mask = timeline["date"] == d
        labels = [
            "Loss announced + capital raise",
            "Bank run / mass withdrawal",
            "FDIC takeover / failure",
        ]
        if mask.any():
            timeline.loc[mask, "event"] = labels[i]

    cols = [
        "date", "event", "price", "ret", "vol_shares", "qspread_pct",
        "amihud_daily", "kyle_lambda", "rvol_20d", "iam_composite",
    ]
    cols = [c for c in cols if c in timeline.columns]
    return timeline[cols]


# ── Run Event Study ────────────────────────────────────────────────────

def run_event_study(df: pd.DataFrame) -> dict:
    """
    Execute full event study analysis.

    Returns dict with all analysis results.
    """
    print("\n" + "=" * 60)
    print("EVENT STUDY — SVB Collapse (March 2023)")
    print("=" * 60)

    # 1. CAR
    print("\n[1/5] Cumulative Abnormal Returns...")
    car = cumulative_abnormal_return(df)
    if not car.empty:
        final_car = car["car"].iloc[-1]
        final_t = car["car_tstat"].iloc[-1]
        print(f"      Final CAR: {final_car:.4f} (t={final_t:.2f})")

    # 2. Early warning signals
    print("[2/5] Early warning signal analysis...")
    warnings = early_warning_analysis(df)
    if not warnings.empty:
        sig = warnings[warnings["significant_5pct"]]
        print(f"      {len(sig)}/{len(warnings)} signals significantly "
              f"elevated pre-crisis (p<0.05)")
        for _, row in sig.iterrows():
            print(f"        {row['signal']}: "
                  f"+{row['pct_change']:.1f}% (t={row['t_stat']:.2f})")

    # 3. Lead-lag analysis
    print("[3/5] Lead-lag analysis (IAM vs returns)...")
    lead_lag = {}
    for sig in ["iam_composite", "iam_lite", "amihud_20d", "kyle_lambda"]:
        if sig in df.columns and df[sig].notna().sum() > 20:
            ll = lead_lag_analysis(df, signal_col=sig)
            lead_lag[sig] = ll

    # 4. Regime transitions
    print("[4/5] Regime transition analysis...")
    transitions = regime_transition_matrix(df)
    if not transitions.empty:
        print("      Transition matrix:")
        print(transitions.to_string())

    # 5. Crisis timeline
    print("[5/5] Building crisis timeline...")
    timeline = crisis_timeline(df)
    print(timeline.to_string(index=False))

    return {
        "car": car,
        "early_warnings": warnings,
        "lead_lag": lead_lag,
        "transitions": transitions,
        "timeline": timeline,
    }
