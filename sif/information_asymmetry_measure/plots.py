"""
Publication-Quality Visualizations
==================================
Professional plots for the IAM research report. Uses matplotlib with
a consistent style suitable for quant research presentation.
"""

import matplotlib

matplotlib.use("Agg")

from pathlib import Path  # noqa: E402

import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from components import zscore  # noqa: E402
from config import Config  # noqa: E402

CFG = Config()
PLOT_DIR = Path(__file__).parent / "plots"
PLOT_DIR.mkdir(exist_ok=True)

# ── Style Configuration ────────────────────────────────────────────────

COLORS = {
    "primary": "#1f77b4",
    "secondary": "#ff7f0e",
    "accent": "#2ca02c",
    "danger": "#d62728",
    "dark": "#2c3e50",
    "light_bg": "#f8f9fa",
    "grid": "#e0e0e0",
}

plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.grid": True,
    "axes.grid.which": "major",
    "grid.alpha": 0.3,
    "grid.color": COLORS["grid"],
    "font.size": 11,
    "axes.titlesize": 13,
    "axes.labelsize": 11,
    "figure.dpi": 150,
    "savefig.dpi": 200,
    "savefig.bbox": "tight",
    "legend.framealpha": 0.9,
    "legend.edgecolor": "none",
})


def _add_collapse_lines(ax, alpha=0.7):
    """Add vertical lines at SVB collapse dates."""
    labels = [
        "Loss announced",
        "Bank run",
        "FDIC takeover",
    ]
    for i, d in enumerate(CFG.collapse_dates):
        dt = pd.Timestamp(d)
        ax.axvline(
            dt, color=COLORS["danger"], linestyle="--",
            alpha=alpha, linewidth=1.2,
            label=labels[i] if i == 0 else None,
        )
        ax.text(
            dt, ax.get_ylim()[1], f" {labels[i]}", fontsize=7,
            rotation=90, va="top", ha="left", color=COLORS["danger"],
            alpha=0.8,
        )


def _format_date_axis(ax):
    """Apply consistent date formatting."""
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha="right")


# ── Individual Plots ───────────────────────────────────────────────────

def plot_iam_dashboard(df: pd.DataFrame):
    """
    4-panel IAM dashboard: price, composite IAM, spread, and volume.
    This is the hero plot for the research report.
    """
    fig, axes = plt.subplots(4, 1, figsize=(14, 12), sharex=True)
    fig.suptitle("Information Asymmetry Measure — SVB Case Study",
                 fontsize=16, fontweight="bold", y=0.98)

    # Panel 1: Price
    ax = axes[0]
    ax.plot(df["date"], df["price"], color=COLORS["dark"], linewidth=1.5)
    ax.set_ylabel("Price ($)")
    ax.set_title("Stock Price", fontsize=11, loc="left")
    _add_collapse_lines(ax)

    # Panel 2: IAM Composite
    ax = axes[1]
    if "iam_composite" in df.columns:
        ax.plot(df["date"], df["iam_composite"],
                color=COLORS["danger"], linewidth=1.5,
                label="IAM Composite")
    if "iam_lite" in df.columns:
        ax.plot(df["date"], df["iam_lite"],
                color=COLORS["secondary"], linewidth=1.2,
                alpha=0.7, label="IAM-Lite")
    ax.axhline(0, color="black", linewidth=0.5, alpha=0.5)
    ax.set_ylabel("IAM Score (z)")
    ax.set_title("Composite IAM (higher = more info asymmetry)",
                 fontsize=11, loc="left")
    ax.legend(loc="upper left", fontsize=9)
    _add_collapse_lines(ax)

    # Panel 3: Spread measures
    ax = axes[2]
    ax.plot(df["date"], df["qspread_pct"],
            color=COLORS["primary"], linewidth=1, alpha=0.7,
            label="Quoted spread %")
    if "cs_spread_20d" in df.columns:
        ax.plot(df["date"], df["cs_spread_20d"],
                color=COLORS["accent"], linewidth=1.5,
                label="CS spread (20d)")
    if "roll_spread" in df.columns:
        ax.plot(df["date"], df["roll_spread"],
                color=COLORS["secondary"], linewidth=1, alpha=0.6,
                label="Roll spread")
    ax.set_ylabel("Spread")
    ax.set_title("Bid-Ask Spread Measures", fontsize=11, loc="left")
    ax.legend(loc="upper left", fontsize=9)
    _add_collapse_lines(ax)

    # Panel 4: Volume
    ax = axes[3]
    if "abn_vol" in df.columns:
        ax.bar(df["date"], df["abn_vol"], color=COLORS["primary"],
               alpha=0.6, width=1.5, label="Abnormal volume")
    ax.axhline(1, color="black", linewidth=0.5, linestyle="--", alpha=0.5)
    ax.set_ylabel("Abn Volume")
    ax.set_title("Abnormal Volume (vs 20d median)",
                 fontsize=11, loc="left")
    _add_collapse_lines(ax)
    _format_date_axis(ax)

    plt.tight_layout()
    fig.savefig(PLOT_DIR / "iam_dashboard.png")
    plt.close(fig)
    print("  Saved: iam_dashboard.png")


def plot_component_timeseries(df: pd.DataFrame):
    """Individual time series for each IAM component."""
    components = {
        "amihud_20d": ("Amihud Illiquidity (20d)", "|ret|/$vol"),
        "kyle_lambda": ("Kyle's Lambda", "Price impact"),
        "rvol_20d": ("Realized Volatility (20d, ann.)", "Volatility"),
        "vol_of_vol": ("Volatility of Volatility", "Vol-of-vol"),
        "ret_autocorr": ("Return Autocorrelation", "Autocorr"),
        "dvol_zscore": ("Dollar Volume Z-Score", "Z-score"),
    }

    available = {k: v for k, v in components.items() if k in df.columns}
    n = len(available)
    if n == 0:
        return

    fig, axes = plt.subplots(n, 1, figsize=(14, 3 * n), sharex=True)
    if n == 1:
        axes = [axes]

    fig.suptitle("IAM Components — Time Series",
                 fontsize=14, fontweight="bold", y=1.01)

    for ax, (col, (title, ylabel)) in zip(axes, available.items()):
        ax.plot(df["date"], df[col], color=COLORS["primary"],
                linewidth=1.2)
        ax.set_ylabel(ylabel, fontsize=9)
        ax.set_title(title, fontsize=10, loc="left")
        _add_collapse_lines(ax, alpha=0.5)

    _format_date_axis(axes[-1])
    plt.tight_layout()
    fig.savefig(PLOT_DIR / "iam_components_timeseries.png")
    plt.close(fig)
    print("  Saved: iam_components_timeseries.png")


def plot_regime_heatmap(df: pd.DataFrame):
    """Heatmap of IAM component z-scores over time with regime bands."""
    z_cols = []
    for col in ["amihud_20d", "qspread_pct", "cs_spread_20d", "rvol_20d",
                "kyle_lambda", "abn_vol"]:
        if col in df.columns:
            z_cols.append(col)

    if not z_cols:
        return

    z_data = pd.DataFrame({
        c: zscore(df[c]) for c in z_cols
    }, index=df["date"])

    fig, ax = plt.subplots(figsize=(14, 5))
    im = ax.pcolormesh(
        z_data.index, range(len(z_cols)), z_data.T.values,
        cmap="RdYlBu_r", vmin=-2, vmax=4, shading="auto"
    )
    ax.set_yticks(range(len(z_cols)))
    ax.set_yticklabels(
        [c.replace("_", " ").title() for c in z_cols], fontsize=9
    )
    ax.set_title(
        "IAM Component Z-Scores Over Time (red = elevated asymmetry)",
        fontsize=13, fontweight="bold",
    )
    plt.colorbar(im, ax=ax, label="Z-score", shrink=0.8)
    _add_collapse_lines(ax, alpha=0.8)
    _format_date_axis(ax)
    plt.tight_layout()
    fig.savefig(PLOT_DIR / "iam_regime_heatmap.png")
    plt.close(fig)
    print("  Saved: iam_regime_heatmap.png")


def plot_event_window(df: pd.DataFrame):
    """Zoomed event window around the SVB collapse."""
    evt = pd.Timestamp("2023-03-08")
    start = evt - pd.Timedelta(days=45)
    end = evt + pd.Timedelta(days=5)
    w = df[(df["date"] >= start) & (df["date"] <= end)].copy()

    if len(w) < 5:
        return

    fig, axes = plt.subplots(3, 1, figsize=(12, 10), sharex=True)
    fig.suptitle("Event Window — SVB Collapse (Feb-Mar 2023)",
                 fontsize=14, fontweight="bold")

    # Price
    ax = axes[0]
    ax.plot(w["date"], w["price"], color=COLORS["dark"],
            linewidth=2, marker="o", markersize=3)
    ax.set_ylabel("Price ($)")
    ax.set_title("Price Collapse", fontsize=11, loc="left")
    _add_collapse_lines(ax)

    # IAM signals
    ax = axes[1]
    for col, label in [
        ("iam_composite", "IAM Composite"),
        ("kyle_lambda", "Kyle Lambda"),
        ("amihud_20d", "Amihud (20d)"),
    ]:
        if col in w.columns:
            vals = w[col].dropna()
            if len(vals) > 0:
                normed = (
                    (w[col] - w[col].mean()) / (w[col].std() + 1e-12)
                )
                ax.plot(w["date"], normed, linewidth=1.5, label=label,
                        marker="o", markersize=2)
    ax.set_ylabel("Normalized signal")
    ax.set_title("IAM Signals (normalized)", fontsize=11, loc="left")
    ax.legend(fontsize=9)
    _add_collapse_lines(ax)

    # Volume spike
    ax = axes[2]
    if "vol_shares" in w.columns:
        ax.bar(w["date"], w["vol_shares"], color=COLORS["primary"],
               alpha=0.7, width=0.8)
    ax.set_ylabel("Share Volume")
    ax.set_title("Trading Volume Explosion", fontsize=11, loc="left")
    _add_collapse_lines(ax)
    _format_date_axis(ax)

    plt.tight_layout()
    fig.savefig(PLOT_DIR / "event_window_collapse.png")
    plt.close(fig)
    print("  Saved: event_window_collapse.png")


def plot_correlation_matrix(df: pd.DataFrame):
    """Publication-quality correlation heatmap of IAM components."""
    cols = [c for c in [
        "ret", "qspread_pct", "amihud_20d", "cs_spread_20d",
        "rvol_20d", "kyle_lambda", "abn_vol", "dvol_zscore",
        "ret_autocorr", "roll_spread", "iam_composite",
    ] if c in df.columns]

    if len(cols) < 3:
        return

    corr = df[cols].dropna().corr()

    fig, ax = plt.subplots(figsize=(10, 8))
    im = ax.imshow(corr.values, cmap="RdBu_r", vmin=-1, vmax=1,
                   aspect="auto")

    labels = [c.replace("_", "\n") for c in cols]
    ax.set_xticks(range(len(cols)))
    ax.set_xticklabels(labels, fontsize=8, rotation=45, ha="right")
    ax.set_yticks(range(len(cols)))
    ax.set_yticklabels(labels, fontsize=8)

    # Annotate cells
    for i in range(len(cols)):
        for j in range(len(cols)):
            val = corr.values[i, j]
            color = "white" if abs(val) > 0.5 else "black"
            ax.text(j, i, f"{val:.2f}", ha="center", va="center",
                    fontsize=7, color=color)

    ax.set_title("IAM Component Correlations",
                 fontsize=13, fontweight="bold")
    plt.colorbar(im, ax=ax, shrink=0.8, label="Pearson r")
    plt.tight_layout()
    fig.savefig(PLOT_DIR / "iam_correlation_matrix.png")
    plt.close(fig)
    print("  Saved: iam_correlation_matrix.png")


def plot_car_analysis(car_df: pd.DataFrame):
    """Cumulative Abnormal Return plot with confidence bands."""
    if car_df is None or car_df.empty:
        return

    fig, axes = plt.subplots(2, 1, figsize=(12, 8), sharex=True)
    fig.suptitle("Cumulative Abnormal Returns — SVB Event Study",
                 fontsize=14, fontweight="bold")

    # CAR
    ax = axes[0]
    ax.plot(car_df["date"], car_df["car"], color=COLORS["danger"],
            linewidth=2, label="CAR")
    ax.fill_between(car_df["date"], car_df["car"], 0,
                    alpha=0.2, color=COLORS["danger"])
    ax.axhline(0, color="black", linewidth=0.5)
    ax.set_ylabel("CAR")
    ax.set_title("Cumulative Abnormal Returns", fontsize=11, loc="left")
    ax.legend(fontsize=9)
    _add_collapse_lines(ax)

    # Daily abnormal returns
    ax = axes[1]
    colors = [COLORS["danger"] if v < 0 else COLORS["accent"]
              for v in car_df["abnormal_ret"]]
    ax.bar(car_df["date"], car_df["abnormal_ret"], color=colors,
           alpha=0.7, width=1)
    ax.axhline(0, color="black", linewidth=0.5)
    ax.set_ylabel("Abnormal Return")
    ax.set_title("Daily Abnormal Returns", fontsize=11, loc="left")
    _add_collapse_lines(ax)
    _format_date_axis(ax)

    plt.tight_layout()
    fig.savefig(PLOT_DIR / "car_analysis.png")
    plt.close(fig)
    print("  Saved: car_analysis.png")


def plot_early_warning(warnings_df: pd.DataFrame):
    """Bar chart of pre-crisis signal elevation."""
    if warnings_df is None or warnings_df.empty:
        return

    fig, ax = plt.subplots(figsize=(10, 6))
    w = warnings_df.sort_values("t_stat", ascending=True)

    colors = [COLORS["danger"] if p < 0.05 else COLORS["grid"]
              for p in w["p_value"]]
    bars = ax.barh(w["signal"], w["t_stat"], color=colors,
                   edgecolor="white")

    ax.axvline(1.96, color="black", linestyle="--", alpha=0.5,
               label="5% significance")
    ax.axvline(-1.96, color="black", linestyle="--", alpha=0.5)

    ax.set_xlabel("t-statistic (pre-crisis vs baseline)")
    ax.set_title("Early Warning Signals — Pre-Crisis Elevation",
                 fontsize=13, fontweight="bold")
    ax.legend(fontsize=9)

    # Add p-value annotations
    for bar, (_, row) in zip(bars, w.iterrows()):
        x = bar.get_width()
        ax.text(x + 0.1, bar.get_y() + bar.get_height() / 2,
                f"p={row['p_value']:.3f}", va="center", fontsize=8)

    plt.tight_layout()
    fig.savefig(PLOT_DIR / "early_warning_signals.png")
    plt.close(fig)
    print("  Saved: early_warning_signals.png")


def plot_lead_lag(lead_lag_results: dict):
    """Cross-correlation plots for IAM signal lead-lag analysis."""
    if not lead_lag_results:
        return

    n = len(lead_lag_results)
    fig, axes = plt.subplots(1, n, figsize=(5 * n, 4), sharey=True)
    if n == 1:
        axes = [axes]

    fig.suptitle("Lead-Lag Analysis: IAM Signals vs Returns",
                 fontsize=13, fontweight="bold")

    for ax, (name, ll_df) in zip(axes, lead_lag_results.items()):
        bar_colors = [
            COLORS["danger"] if lag > 0 else
            COLORS["primary"] if lag < 0 else
            COLORS["dark"]
            for lag in ll_df["lag"]
        ]
        ax.bar(ll_df["lag"], ll_df["correlation"],
               color=bar_colors, alpha=0.7)
        ax.axhline(0, color="black", linewidth=0.5)
        ax.axvline(0, color="black", linewidth=0.5,
                   linestyle="--", alpha=0.3)
        ax.set_xlabel("Lag (+ = signal leads returns)")
        ax.set_title(name.replace("_", " ").title(), fontsize=10)

    axes[0].set_ylabel("Correlation")
    plt.tight_layout()
    fig.savefig(PLOT_DIR / "lead_lag_analysis.png")
    plt.close(fig)
    print("  Saved: lead_lag_analysis.png")


def plot_drawdown_with_iam(df: pd.DataFrame):
    """Overlay drawdown with IAM composite to show leading relationship."""
    fig, ax1 = plt.subplots(figsize=(14, 6))

    # Drawdown
    cum_ret = (1 + df["ret"].fillna(0)).cumprod()
    drawdown = cum_ret / cum_ret.cummax() - 1

    ax1.fill_between(df["date"], drawdown, 0,
                     alpha=0.3, color=COLORS["primary"], label="Drawdown")
    ax1.set_ylabel("Drawdown", color=COLORS["primary"])
    ax1.tick_params(axis="y", labelcolor=COLORS["primary"])

    # IAM overlay
    ax2 = None
    if "iam_composite" in df.columns:
        ax2 = ax1.twinx()
        ax2.plot(df["date"], df["iam_composite"],
                 color=COLORS["danger"], linewidth=1.5,
                 label="IAM Composite")
        ax2.set_ylabel("IAM Composite (z)", color=COLORS["danger"])
        ax2.tick_params(axis="y", labelcolor=COLORS["danger"])

    ax1.set_title("Drawdown vs IAM Composite — Does IAM Lead?",
                  fontsize=13, fontweight="bold")
    _add_collapse_lines(ax1)
    _format_date_axis(ax1)

    lines1, labels1 = ax1.get_legend_handles_labels()
    if ax2 is not None:
        lines2, labels2 = ax2.get_legend_handles_labels()
    else:
        lines2, labels2 = [], []
    ax1.legend(lines1 + lines2, labels1 + labels2,
               loc="lower left", fontsize=9)

    plt.tight_layout()
    fig.savefig(PLOT_DIR / "drawdown_vs_iam.png")
    plt.close(fig)
    print("  Saved: drawdown_vs_iam.png")


def plot_monthly_iam(monthly: pd.DataFrame):
    """Monthly IAM bar chart."""
    if monthly is None or monthly.empty:
        return
    if "iam_composite" not in monthly.columns:
        return

    fig, ax = plt.subplots(figsize=(12, 5))
    colors = [COLORS["danger"] if v > 0 else COLORS["primary"]
              for v in monthly["iam_composite"].fillna(0)]
    ax.bar(monthly["date"], monthly["iam_composite"],
           color=colors, width=20, alpha=0.8, edgecolor="white")
    ax.axhline(0, color="black", linewidth=0.5)
    ax.set_ylabel("IAM Composite (z)")
    ax.set_title("Monthly IAM Composite — SVB",
                 fontsize=13, fontweight="bold")
    _format_date_axis(ax)
    plt.tight_layout()
    fig.savefig(PLOT_DIR / "monthly_iam.png")
    plt.close(fig)
    print("  Saved: monthly_iam.png")


# ── Master Plot Generator ──────────────────────────────────────────────

def generate_all_plots(daily: pd.DataFrame,
                       monthly: pd.DataFrame = None,
                       breaks: pd.DataFrame = None,
                       event_results: dict = None):
    """Generate all publication-quality plots."""
    print("\nGenerating plots...")

    plot_iam_dashboard(daily)
    plot_component_timeseries(daily)
    plot_regime_heatmap(daily)
    plot_event_window(daily)
    plot_correlation_matrix(daily)
    plot_drawdown_with_iam(daily)

    if monthly is not None:
        plot_monthly_iam(monthly)

    if event_results:
        if "car" in event_results:
            plot_car_analysis(event_results["car"])
        if "early_warnings" in event_results:
            plot_early_warning(event_results["early_warnings"])
        if "lead_lag" in event_results:
            plot_lead_lag(event_results["lead_lag"])

    print(f"All plots saved to {PLOT_DIR}/")
