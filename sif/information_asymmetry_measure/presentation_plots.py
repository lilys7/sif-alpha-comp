"""
Presentation-Specific Plots
============================
Generates a small set of polished, presentation-ready visuals that are
not part of the standard analysis output. Designed to be embedded in
the Beamer deck (presentation.tex).

Outputs (plots/):
    pres_hero.png            — SVB price + IAM composite, dual axis
    pres_predictive.png      — t-statistics across forward horizons
    pres_pca_loadings.png    — PC1 loadings bar chart
    pres_framework.png       — methodology framework block diagram
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

from pathlib import Path  # noqa: E402

import matplotlib.patches as patches  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from backtests import predictive_regression  # noqa: E402
from components import compute_all_components  # noqa: E402
from pipeline import load_svb_features  # noqa: E402

PLOTS_DIR = Path(__file__).parent / "plots"
PLOTS_DIR.mkdir(parents=True, exist_ok=True)

EVENT_DATES = [pd.Timestamp(d) for d in
               ("2023-03-08", "2023-03-09", "2023-03-10")]
ESTIMATION_END = pd.Timestamp("2023-01-01")


# ── Hero plot ─────────────────────────────────────────────────────────

def plot_hero(df: pd.DataFrame, path: Path) -> None:
    """SVB price (left axis) + IAM composite (right axis), with the
    March collapse marked. The single image that should headline the
    deck."""
    fig, ax1 = plt.subplots(figsize=(13, 5.5))

    color_price = "#1f3a93"
    color_iam = "#c0392b"

    ax1.plot(df["date"], df["price"], color=color_price, linewidth=2,
             label="SIVB price")
    ax1.set_ylabel("SIVB price (USD)", color=color_price, fontsize=12)
    ax1.tick_params(axis="y", labelcolor=color_price)
    ax1.set_xlabel("Date", fontsize=12)
    ax1.grid(True, alpha=0.25)

    ax2 = ax1.twinx()
    ax2.plot(df["date"], df["iam_composite"], color=color_iam,
             linewidth=1.6, alpha=0.85, label="IAM composite")
    ax2.fill_between(df["date"], 0, df["iam_composite"],
                     where=df["iam_composite"] > 0,
                     color=color_iam, alpha=0.12)
    ax2.set_ylabel("IAM composite (rolling z-score)",
                   color=color_iam, fontsize=12)
    ax2.tick_params(axis="y", labelcolor=color_iam)
    ax2.axhline(0, color="black", linewidth=0.5, alpha=0.4)

    for d in EVENT_DATES:
        ax1.axvline(d, color="gray", linestyle="--", alpha=0.5, linewidth=1)
    ax1.annotate("Mar 8: $1.8B loss\nannounced\n→ collapse",
                 xy=(EVENT_DATES[0], df["price"].iloc[-1] + 20),
                 ha="right", fontsize=9, color="black",
                 bbox=dict(boxstyle="round,pad=0.3", fc="white",
                           ec="gray", alpha=0.85))

    fig.suptitle("Silicon Valley Bank — Price collapse & rising information asymmetry",
                 fontsize=14, fontweight="bold")
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


# ── Predictive horizon plot ──────────────────────────────────────────

def plot_predictive_horizons(df: pd.DataFrame, path: Path) -> None:
    """t-statistics from forward-return regressions across horizons,
    for the four main IAM signals."""
    signals = {
        "iam_composite": "IAM composite",
        "iam_lite":      "IAM lite",
        "rvol_20d":      "Realized volatility",
        "kyle_lambda":   "Kyle's lambda",
    }
    horizons = [1, 2, 3, 5, 10, 20]

    fig, ax = plt.subplots(figsize=(11, 5))

    palette = ["#c0392b", "#e67e22", "#16a085", "#2980b9"]
    width = 0.18
    x = np.arange(len(horizons))

    for i, (col, label) in enumerate(signals.items()):
        if col not in df.columns:
            continue
        res = predictive_regression(df, signal_col=col, horizons=horizons)
        t_stats = [
            res.loc[res["horizon"] == h, "t_stat"].iloc[0]
            if (res["horizon"] == h).any() else 0
            for h in horizons
        ]
        ax.bar(x + (i - 1.5) * width, t_stats, width, label=label,
               color=palette[i], alpha=0.85)

    ax.axhline(0, color="black", linewidth=0.5)
    ax.axhline(-1.96, color="red", linestyle="--", alpha=0.6,
               label="±1.96 (5% sig.)")
    ax.axhline(1.96, color="red", linestyle="--", alpha=0.6)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{h}d" for h in horizons])
    ax.set_xlabel("Forward return horizon")
    ax.set_ylabel("Regression t-statistic\n(forward return on lagged signal)")
    ax.set_title("Predictive power of IAM signals across forward horizons",
                 fontsize=13, fontweight="bold")
    ax.legend(loc="lower right", fontsize=9)
    ax.grid(True, alpha=0.25, axis="y")

    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


# ── PCA loadings ──────────────────────────────────────────────────────

def plot_pca_loadings(df: pd.DataFrame, path: Path) -> None:
    """PC1 loadings of the 6 core IAM components."""
    cols = ["amihud_20d", "qspread_pct", "cs_spread_20d",
            "abn_vol", "rvol_20d", "kyle_lambda"]
    cols = [c for c in cols if c in df.columns]
    X = df[cols].dropna().values
    if X.shape[0] < 10:
        return
    Xc = (X - X.mean(axis=0)) / (X.std(axis=0) + 1e-12)
    U, s, Vt = np.linalg.svd(Xc, full_matrices=False)
    var_explained = s ** 2 / (s ** 2).sum()

    pc1 = Vt[0]
    # Sign convention: make PC1 positive in expectation
    if pc1.sum() < 0:
        pc1 = -pc1

    fig, ax = plt.subplots(figsize=(10, 4.8))
    order = np.argsort(np.abs(pc1))[::-1]
    labels = [cols[i] for i in order]
    vals = pc1[order]
    colors = ["#c0392b" if v > 0 else "#2980b9" for v in vals]
    ax.barh(range(len(vals)), vals, color=colors, alpha=0.85)
    ax.set_yticks(range(len(vals)))
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.axvline(0, color="black", linewidth=0.5)
    ax.set_xlabel("PC1 loading")
    ax.set_title(f"PC1 of core IAM components — explains "
                 f"{var_explained[0]:.1%} of variance",
                 fontsize=13, fontweight="bold")
    ax.grid(True, alpha=0.25, axis="x")
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


# ── Framework diagram ────────────────────────────────────────────────

def plot_framework(path: Path) -> None:
    """Block-diagram of the IAM pipeline (rendered as a figure rather
    than typeset, so it can drop directly into the Beamer deck)."""

    fig, ax = plt.subplots(figsize=(13, 5.5))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 50)
    ax.axis("off")

    def box(x, y, w, h, text, color, fontsize=11, weight="normal"):
        rect = patches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.6",
            linewidth=1.5, edgecolor="black", facecolor=color, alpha=0.9,
        )
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
                fontsize=fontsize, fontweight=weight, wrap=True)

    def arrow(x1, y1, x2, y2):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="->", lw=2, color="#444"))

    # Row 1 — inputs
    box(2,  35, 18, 9, "CRSP daily\nstock file\n(SVB OHLCV + quotes)",
        "#d5e8f7", 10)
    box(2,  18, 18, 9, "yfinance OHLCV\n(FRCB, WAL, JPM,\nBAC, WFC)",
        "#d5e8f7", 10)

    # Row 2 — components
    box(28, 26, 22, 13,
        "components.py\n14 microstructure features\n"
        "Amihud · Kyle's λ · Roll · CS\n"
        "abn vol · realized vol · …",
        "#fde9b4", 10, "bold")

    # Row 3 — composite
    box(58, 31, 18, 8, "IAM composite\n(z-score blend, 6 signals)",
        "#f9c2bf", 10, "bold")
    box(58, 18, 18, 8, "IAM lite\n(OHLCV-only, 4 signals)",
        "#fce4cf", 10, "bold")

    # Row 4 — analyses
    box(82, 38, 16, 8, "Event study\n(CAR, early warnings)",
        "#cdebc0", 10)
    box(82, 27, 16, 8, "Predictive regs\n(Granger, IC, PCA)",
        "#cdebc0", 10)
    box(82, 16, 16, 8, "Cross-sectional\nrank ordering",
        "#cdebc0", 10)

    arrow(20, 39, 28, 36)
    arrow(20, 22, 28, 30)
    arrow(50, 35, 58, 35)
    arrow(50, 30, 58, 22)
    arrow(76, 36, 82, 41)
    arrow(76, 33, 82, 31)
    arrow(76, 22, 82, 20)

    ax.text(50, 47, "Information Asymmetry Measure — analytical pipeline",
            ha="center", fontsize=14, fontweight="bold")
    ax.text(50, 4,
            "single-stock anchor (SVB) on the top input lane;  "
            "cross-sectional cohort on the bottom lane",
            ha="center", fontsize=9, style="italic", color="#555")

    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


# ── Main ─────────────────────────────────────────────────────────────

def main() -> None:
    print("Generating presentation plots...")
    df = compute_all_components(load_svb_features())

    plot_hero(df, PLOTS_DIR / "pres_hero.png")
    print("  saved plots/pres_hero.png")

    plot_predictive_horizons(df, PLOTS_DIR / "pres_predictive.png")
    print("  saved plots/pres_predictive.png")

    plot_pca_loadings(df, PLOTS_DIR / "pres_pca_loadings.png")
    print("  saved plots/pres_pca_loadings.png")

    plot_framework(PLOTS_DIR / "pres_framework.png")
    print("  saved plots/pres_framework.png")


if __name__ == "__main__":
    main()
