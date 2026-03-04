"""
Signal Evaluation & Backtesting
================================
For a single-stock case study, we evaluate predictive power of IAM signals
rather than constructing long-short portfolios. This module provides:

1. Predictive regressions (forward returns on lagged IAM)
2. Granger causality tests
3. Rolling signal metrics (IC, hit rate)
4. Regime-conditional analysis
5. Information content decomposition via PCA
"""

import numpy as np
import pandas as pd
from scipy import stats as sp_stats

# ── Predictive Regressions ─────────────────────────────────────────────


def predictive_regression(
    df: pd.DataFrame,
    signal_col: str,
    ret_col: str = "ret",
    horizons: list[int] | None = None,
) -> pd.DataFrame:
    """
    OLS regression of forward returns on lagged IAM signal.

    Tests: ret_{t+h} = alpha + beta * IAM_t + epsilon

    Parameters
    ----------
    df : DataFrame with signal and return columns
    signal_col : IAM signal column name
    horizons : list of forward return horizons (days)

    Returns
    -------
    DataFrame with beta, t-stat, R-squared, p-value per horizon
    """
    if horizons is None:
        horizons = [1, 2, 3, 5, 10, 20]

    results = []
    for h in horizons:
        # Forward return
        if h > 1:
            fwd_ret = (
                df[ret_col].iloc[::-1].rolling(h).sum().iloc[::-1]
            )
        else:
            fwd_ret = df[ret_col].shift(-1)

        valid = df[[signal_col]].copy()
        valid["fwd_ret"] = fwd_ret
        valid = valid.dropna()

        if len(valid) < 20:
            continue

        x = valid[signal_col].values
        y = valid["fwd_ret"].values

        # OLS
        n = len(x)
        X = np.column_stack([np.ones(n), x])
        beta = np.linalg.lstsq(X, y, rcond=None)[0]
        resid = y - X @ beta
        sse = np.sum(resid ** 2)
        sst = np.sum((y - y.mean()) ** 2)
        r_sq = 1 - sse / (sst + 1e-12)

        # Standard errors
        se = np.sqrt(np.diag(
            sse / (n - 2)
            * np.linalg.inv(X.T @ X + np.eye(2) * 1e-12)
        ))
        t_stat = beta[1] / (se[1] + 1e-12)
        p_val = 2 * (1 - sp_stats.t.cdf(abs(t_stat), df=n - 2))

        results.append({
            "horizon": h,
            "alpha": beta[0],
            "beta": beta[1],
            "t_stat": t_stat,
            "p_value": p_val,
            "r_squared": r_sq,
            "n_obs": n,
            "significant": p_val < 0.05,
        })

    return pd.DataFrame(results)


def multivariate_regression(
    df: pd.DataFrame,
    signal_cols: list[str],
    ret_col: str = "ret",
    horizon: int = 5,
) -> dict:
    """
    Multiple regression of forward returns on several IAM signals.

    Assesses which components carry independent predictive content.
    """
    fwd_ret = df[ret_col].iloc[::-1].rolling(horizon).sum().iloc[::-1]
    valid = df[signal_cols].copy()
    valid["fwd_ret"] = fwd_ret
    valid = valid.dropna()

    if len(valid) < 30:
        return {}

    y = valid["fwd_ret"].values
    X = valid[signal_cols].values
    X = np.column_stack([np.ones(len(X)), X])

    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    resid = y - X @ beta
    n, k = X.shape
    sse = np.sum(resid ** 2)
    sst = np.sum((y - y.mean()) ** 2)
    r_sq = 1 - sse / (sst + 1e-12)
    adj_r_sq = 1 - (1 - r_sq) * (n - 1) / (n - k)

    var_beta = (
        sse / (n - k)
        * np.linalg.inv(X.T @ X + np.eye(k) * 1e-12)
    )
    se = np.sqrt(np.diag(var_beta))
    t_stats = beta / (se + 1e-12)

    return {
        "coefficients": dict(zip(["const"] + signal_cols, beta)),
        "t_stats": dict(zip(["const"] + signal_cols, t_stats)),
        "r_squared": r_sq,
        "adj_r_squared": adj_r_sq,
        "n_obs": n,
    }


# ── Granger Causality ──────────────────────────────────────────────────

def granger_causality(
    df: pd.DataFrame,
    signal_col: str,
    ret_col: str = "ret",
    max_lag: int = 5,
) -> pd.DataFrame:
    """
    Granger causality test: does IAM signal Granger-cause returns?

    Compares restricted model (AR lags of returns only) vs
    unrestricted model (AR lags + lagged IAM signal).
    """
    results = []
    for lag in range(1, max_lag + 1):
        valid = df[[ret_col, signal_col]].dropna().copy()
        if len(valid) < 2 * lag + 10:
            continue

        # Build lagged features
        y = valid[ret_col].iloc[lag:].values
        X_restricted = np.column_stack([
            valid[ret_col].shift(i).iloc[lag:].values
            for i in range(1, lag + 1)
        ])
        X_unrestricted = np.column_stack([
            X_restricted,
            *[valid[signal_col].shift(i).iloc[lag:].values
              for i in range(1, lag + 1)]
        ])

        # Drop NaN rows
        mask = (
            ~np.isnan(y)
            & ~np.any(np.isnan(X_unrestricted), axis=1)
        )
        y = y[mask]
        X_r = X_restricted[mask]
        X_u = X_unrestricted[mask]

        n = len(y)
        if n < 2 * lag + 10:
            continue

        # Add intercepts
        X_r = np.column_stack([np.ones(n), X_r])
        X_u = np.column_stack([np.ones(n), X_u])

        # Fit both models
        sse_r = np.sum(
            (y - X_r @ np.linalg.lstsq(X_r, y, rcond=None)[0]) ** 2
        )
        sse_u = np.sum(
            (y - X_u @ np.linalg.lstsq(X_u, y, rcond=None)[0]) ** 2
        )

        # F-test
        df1 = lag  # additional parameters
        df2 = n - X_u.shape[1]
        if df2 <= 0 or sse_u <= 0:
            continue
        f_stat = ((sse_r - sse_u) / df1) / (sse_u / df2)
        p_val = 1 - sp_stats.f.cdf(f_stat, df1, df2)

        results.append({
            "lag": lag,
            "f_stat": f_stat,
            "p_value": p_val,
            "sse_restricted": sse_r,
            "sse_unrestricted": sse_u,
            "granger_causes": p_val < 0.05,
        })

    return pd.DataFrame(results)


# ── Rolling Signal Metrics ─────────────────────────────────────────────

def rolling_information_coefficient(
    df: pd.DataFrame,
    signal_col: str,
    ret_col: str = "ret",
    window: int = 60,
    horizon: int = 5,
) -> pd.Series:
    """
    Rolling rank IC: Spearman correlation between signal and
    forward returns over a rolling window.
    """
    fwd_ret = df[ret_col].iloc[::-1].rolling(horizon).sum().iloc[::-1]
    signal = df[signal_col]

    ic = pd.Series(np.nan, index=df.index)
    for i in range(window, len(df)):
        s = signal.iloc[i - window:i]
        f = fwd_ret.iloc[i - window:i]
        valid = s.notna() & f.notna()
        if valid.sum() < 10:
            continue
        ic.iloc[i] = sp_stats.spearmanr(
            s[valid].values, f[valid].values
        )[0]

    return ic


def hit_rate(
    df: pd.DataFrame,
    signal_col: str,
    ret_col: str = "ret",
    threshold: float = 0,
) -> dict:
    """
    Compute directional accuracy: how often does a high IAM signal
    correctly predict negative forward returns?
    """
    signal = df[signal_col]
    fwd_ret = df[ret_col].shift(-1)

    valid = signal.notna() & fwd_ret.notna()
    s = signal[valid]
    f = fwd_ret[valid]

    # High IAM should predict negative returns (risk signal)
    high_signal = s > s.median()
    correct = (
        (high_signal & (f < threshold))
        | (~high_signal & (f >= threshold))
    )

    n = len(s)
    hits = correct.sum()
    rate = hits / n if n > 0 else np.nan

    # Binomial test
    p_val = sp_stats.binomtest(hits, n, 0.5).pvalue if n > 0 else np.nan

    return {
        "hit_rate": rate,
        "n_obs": n,
        "n_correct": hits,
        "p_value": p_val,
        "significant": p_val < 0.05 if not np.isnan(p_val) else False,
    }


# ── PCA Information Decomposition ──────────────────────────────────────

def pca_decomposition(
    df: pd.DataFrame,
    component_cols: list[str] | None = None,
) -> dict:
    """
    PCA on IAM components to extract orthogonal information factors.

    Returns eigenvalues, loadings, and explained variance ratios.
    """
    if component_cols is None:
        component_cols = [
            "amihud_20d", "qspread_pct", "cs_spread_20d", "rvol_20d",
            "kyle_lambda", "abn_vol",
        ]
    cols = [c for c in component_cols if c in df.columns]
    if len(cols) < 2:
        return {}

    data = df[cols].dropna()
    if len(data) < 20:
        return {}

    # Standardize
    X = (data - data.mean()) / (data.std() + 1e-12)

    # Eigen decomposition
    cov = X.T @ X / (len(X) - 1)
    eigenvalues, eigenvectors = np.linalg.eigh(cov.values)

    # Sort descending
    idx = eigenvalues.argsort()[::-1]
    eigenvalues = eigenvalues[idx]
    eigenvectors = eigenvectors[:, idx]

    explained = eigenvalues / eigenvalues.sum()
    cumulative = np.cumsum(explained)

    loadings = pd.DataFrame(
        eigenvectors,
        index=cols,
        columns=[f"PC{i + 1}" for i in range(len(cols))],
    )

    return {
        "eigenvalues": eigenvalues,
        "explained_variance": explained,
        "cumulative_variance": cumulative,
        "loadings": loadings,
        "n_obs": len(data),
    }


# ── Full Backtest Report ───────────────────────────────────────────────

def run_signal_evaluation(df: pd.DataFrame) -> dict:
    """
    Execute full signal evaluation suite.

    Returns dict with all analysis results.
    """
    print("\n" + "=" * 60)
    print("SIGNAL EVALUATION & BACKTESTING")
    print("=" * 60)

    results = {}

    # 1. Predictive regressions for each signal
    print("\n[1/5] Predictive regressions...")
    signals = ["iam_composite", "iam_lite", "amihud_20d", "kyle_lambda",
               "rvol_20d", "qspread_pct"]
    signals = [
        s for s in signals
        if s in df.columns and df[s].notna().sum() > 30
    ]

    pred_regs = {}
    for sig in signals:
        pr = predictive_regression(df, sig)
        if not pr.empty:
            pred_regs[sig] = pr
            best = pr.loc[pr["t_stat"].abs().idxmax()]
            star = "*" if best["significant"] else ""
            print(
                f"  {sig}: best at h={int(best['horizon'])}d, "
                f"beta={best['beta']:.6f}, t={best['t_stat']:.2f}{star}"
            )
    results["predictive_regressions"] = pred_regs

    # 2. Multivariate regression
    print("\n[2/5] Multivariate regression...")
    mv_signals = [
        s for s in ["amihud_20d", "rvol_20d", "kyle_lambda", "qspread_pct"]
        if s in df.columns
    ]
    if len(mv_signals) >= 2:
        mv = multivariate_regression(df, mv_signals, horizon=5)
        if mv:
            print(
                f"  R-squared: {mv['r_squared']:.4f} "
                f"(adj: {mv['adj_r_squared']:.4f})"
            )
            for name, t in mv["t_stats"].items():
                if name != "const":
                    star = "*" if abs(t) > 1.96 else ""
                    print(f"    {name}: t={t:.2f}{star}")
        results["multivariate"] = mv

    # 3. Granger causality
    print("\n[3/5] Granger causality tests...")
    granger = {}
    for sig in ["iam_composite", "iam_lite"]:
        if sig in df.columns and df[sig].notna().sum() > 30:
            gc = granger_causality(df, sig)
            if not gc.empty:
                granger[sig] = gc
                gc_sig = gc[gc["granger_causes"]]
                if len(gc_sig) > 0:
                    print(
                        f"  {sig} Granger-causes returns at "
                        f"lag(s): {gc_sig['lag'].tolist()}"
                    )
                else:
                    print(
                        f"  {sig}: no significant Granger causality"
                    )
    results["granger"] = granger

    # 4. Hit rate analysis
    print("\n[4/5] Hit rate (directional accuracy)...")
    hit_rates = {}
    for sig in signals:
        hr = hit_rate(df, sig)
        hit_rates[sig] = hr
        star = "*" if hr.get("significant", False) else ""
        print(
            f"  {sig}: {hr['hit_rate']:.1%} "
            f"(n={hr['n_obs']}, p={hr.get('p_value', np.nan):.3f})"
            f"{star}"
        )
    results["hit_rates"] = hit_rates

    # 5. PCA decomposition
    print("\n[5/5] PCA information decomposition...")
    pca = pca_decomposition(df)
    if pca:
        ev = pca["explained_variance"]
        cv = pca["cumulative_variance"]
        print(f"  PC1 explains {ev[0]:.1%} of variance")
        print(
            f"  First 3 PCs: "
            f"{cv[min(2, len(cv) - 1)]:.1%}"
        )
        print("  PC1 loadings:")
        for name, load in pca["loadings"]["PC1"].items():
            print(f"    {name}: {load:.3f}")
    results["pca"] = pca

    return results
