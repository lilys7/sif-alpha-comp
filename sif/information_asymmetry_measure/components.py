"""
IAM Component Calculations
==========================
Modular feature engineering for Information Asymmetry Measure (IAM).

Each function takes a DataFrame with standard columns and returns a Series
or modifies the DataFrame in place. Designed for single-stock and
cross-sectional use.

References
----------
- Amihud (2002): "Illiquidity and stock returns"
- Corwin & Schultz (2012): "A simple way to estimate bid-ask spreads"
- Kyle (1985): "Continuous auctions and insider trading"
- Roll (1984): "A simple implicit measure of the effective bid-ask spread"
"""

import numpy as np
import pandas as pd

EPS = 1e-12


# ── Liquidity & Spread Components ──────────────────────────────────────

def amihud_illiquidity(ret: pd.Series, dollar_vol: pd.Series) -> pd.Series:
    """Daily Amihud (2002) illiquidity: |return| / dollar volume."""
    return ret.abs() / (dollar_vol + EPS)


def amihud_rolling(amihud: pd.Series, window: int = 20) -> pd.Series:
    """Rolling median of Amihud illiquidity (robust to outliers)."""
    return amihud.rolling(window, min_periods=window).median()


def quoted_spread(ask: pd.Series, bid: pd.Series) -> pd.Series:
    """Absolute quoted spread: ask - bid."""
    return ask - bid


def relative_spread(ask: pd.Series, bid: pd.Series) -> pd.Series:
    """Relative quoted spread: (ask - bid) / midpoint."""
    mid = (ask + bid) / 2
    return (ask - bid) / (mid + EPS)


def corwin_schultz_spread(high: pd.Series, low: pd.Series) -> pd.Series:
    """
    Corwin-Schultz (2012) high-low spread estimator.

    Uses two consecutive days' high/low prices to decompose the range
    into a spread component and a volatility component.
    """
    valid = (high > 0) & (low > 0)
    H, L = high[valid], low[valid]
    H1, L1 = H.shift(1), L.shift(1)

    beta = (np.log(H / L)) ** 2 + (np.log(H1 / L1)) ** 2
    gamma = (np.log(np.maximum(H, H1) / np.minimum(L, L1))) ** 2

    k = 3 - 2 * np.sqrt(2)
    alpha = (np.sqrt(2 * beta) - np.sqrt(beta)) / k - np.sqrt(gamma / k)

    S = 2 * (np.exp(alpha) - 1) / (np.exp(alpha) + 1)

    result = pd.Series(np.nan, index=high.index)
    result.loc[valid] = S
    return result


def roll_spread(ret: pd.Series) -> pd.Series:
    """
    Roll (1984) implicit spread estimator.

    S = 2 * sqrt(-cov(r_t, r_{t-1})) when cov < 0, else 0.
    Computed on a rolling 20-day window.
    """
    cov = ret.rolling(20, min_periods=15).apply(
        lambda x: np.cov(x[1:], x[:-1])[0, 1], raw=True
    )
    return 2 * np.sqrt(np.maximum(-cov, 0))


# ── Volume & Attention Components ──────────────────────────────────────

def abnormal_volume(vol: pd.Series, window: int = 20) -> pd.Series:
    """Volume relative to rolling median (robust attention proxy)."""
    med = vol.rolling(window, min_periods=window).median()
    return vol / (med + EPS)


def log_turnover(
    vol_shares: pd.Series, mkt_cap: pd.Series, price: pd.Series
) -> pd.Series:
    """Log turnover: log(shares traded / shares outstanding)."""
    shares_out = mkt_cap / (price + EPS)
    turnover = vol_shares / (shares_out + EPS)
    return np.log1p(turnover)


def dollar_volume_zscore(
    dollar_vol: pd.Series, window: int = 60
) -> pd.Series:
    """Rolling z-score of log dollar volume."""
    ldv = np.log1p(dollar_vol)
    mu = ldv.rolling(window, min_periods=20).mean()
    sigma = ldv.rolling(window, min_periods=20).std()
    return (ldv - mu) / (sigma + EPS)


# ── Volatility Components ──────────────────────────────────────────────

def realized_volatility(
    ret: pd.Series, window: int = 20, annualize: bool = True
) -> pd.Series:
    """Rolling realized volatility."""
    vol = ret.rolling(window, min_periods=window).std()
    if annualize:
        vol *= np.sqrt(252)
    return vol


def volatility_of_volatility(
    vol: pd.Series, window: int = 20
) -> pd.Series:
    """Vol-of-vol: rolling std of realized volatility."""
    return vol.rolling(window, min_periods=window).std()


def parkinson_volatility(
    high: pd.Series, low: pd.Series, window: int = 20
) -> pd.Series:
    """
    Parkinson (1980) range-based volatility estimator.

    More efficient than close-to-close by using high-low range.
    """
    daily_var = (np.log(high / low)) ** 2 / (4 * np.log(2))
    return np.sqrt(
        daily_var.rolling(window, min_periods=window).mean() * 252
    )


# ── Return-Based Signals ───────────────────────────────────────────────

def kyle_lambda(
    ret: pd.Series, dollar_vol: pd.Series, window: int = 20
) -> pd.Series:
    """
    Kyle's Lambda proxy: slope of return on signed sqrt dollar volume.

    Higher lambda => more price impact => more information asymmetry.
    """
    sign_flow = np.sign(ret) * np.sqrt(dollar_vol + EPS)

    def _ols_slope(y, x):
        if len(y) < 10 or np.std(x) < EPS:
            return np.nan
        xm = x - x.mean()
        return np.dot(xm, y) / (np.dot(xm, xm) + EPS)

    result = pd.Series(np.nan, index=ret.index)
    for i in range(window, len(ret)):
        y = ret.iloc[i - window:i].values
        x = sign_flow.iloc[i - window:i].values
        mask = ~(np.isnan(y) | np.isnan(x))
        if mask.sum() >= 10:
            result.iloc[i] = abs(_ols_slope(y[mask], x[mask]))
    return result


def return_autocorrelation(ret: pd.Series, window: int = 20) -> pd.Series:
    """
    Rolling first-order return autocorrelation.

    Negative autocorrelation => bid-ask bounce (microstructure noise).
    Positive autocorrelation => momentum / slow information diffusion.
    """
    return ret.rolling(window, min_periods=15).apply(
        lambda x: pd.Series(x).autocorr(lag=1), raw=True
    )


# ── Composite IAM Construction ─────────────────────────────────────────

def zscore(series: pd.Series, window: int = 60) -> pd.Series:
    """Rolling z-score for cross-time normalization."""
    mu = series.rolling(window, min_periods=20).mean()
    sigma = series.rolling(window, min_periods=20).std()
    return (series - mu) / (sigma + EPS)


def composite_iam(
    components: dict[str, pd.Series],
    weights: dict[str, float] | None = None,
) -> pd.Series:
    """
    Build composite IAM as weighted sum of z-scored components.

    Parameters
    ----------
    components : dict
        Name -> Series of raw IAM components.
    weights : dict, optional
        Name -> weight. Defaults to equal weight.

    Returns
    -------
    pd.Series
        Composite IAM score (higher = more information asymmetry).
    """
    if weights is None:
        weights = {k: 1.0 / len(components) for k in components}

    zscored = {}
    for name, series in components.items():
        zscored[name] = zscore(series)

    df = pd.DataFrame(zscored)
    w = pd.Series(weights)
    min_valid = max(1, len(components) // 2)
    valid_mask = df.notna().sum(axis=1) >= min_valid
    result = df.fillna(0).mul(w).sum(axis=1)
    result[~valid_mask] = np.nan
    return result


def compute_all_components(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute all IAM components from a features DataFrame.

    Expected columns: date, price, ret, vol_shares, dollar_vol, mkt_cap,
                      qspread, qspread_pct, amihud, cs_spread

    Returns a new DataFrame with all original + computed columns.
    """
    out = df.copy()

    # Amihud
    out["amihud_daily"] = amihud_illiquidity(out["ret"], out["dollar_vol"])
    out["amihud_20d"] = amihud_rolling(out["amihud_daily"])

    # Spreads
    out["cs_spread_20d"] = out["cs_spread"].rolling(
        20, min_periods=10
    ).median()
    out["roll_spread"] = roll_spread(out["ret"])

    # Volume
    out["abn_vol"] = abnormal_volume(out["vol_shares"])
    out["log_turnover"] = log_turnover(
        out["vol_shares"], out["mkt_cap"], out["price"]
    )
    out["dvol_zscore"] = dollar_volume_zscore(out["dollar_vol"])

    # Volatility
    out["rvol_20d"] = realized_volatility(out["ret"])
    out["vol_of_vol"] = volatility_of_volatility(out["rvol_20d"])

    # Return signals
    out["kyle_lambda"] = kyle_lambda(out["ret"], out["dollar_vol"])
    out["ret_autocorr"] = return_autocorrelation(out["ret"])

    # Composite IAM (full)
    iam_components = {
        "amihud": out["amihud_20d"],
        "spread": out["qspread_pct"],
        "cs_spread": out["cs_spread_20d"],
        "abn_volume": out["abn_vol"],
        "volatility": out["rvol_20d"],
        "kyle_lambda": out["kyle_lambda"],
    }
    out["iam_composite"] = composite_iam(iam_components)

    # IAM-Lite (daily data only, no microstructure)
    iam_lite_components = {
        "amihud": out["amihud_20d"],
        "volatility": out["rvol_20d"],
        "abn_volume": out["abn_vol"],
        "roll_spread": out["roll_spread"],
    }
    out["iam_lite"] = composite_iam(iam_lite_components)

    return out
