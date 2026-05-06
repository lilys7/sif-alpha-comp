# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the analysis

Everything is driven from the project directory (`information_asymmetry_measure/`):

```bash
python run_analysis.py        # full pipeline + event study + signal eval + plots
python pipeline.py            # pipeline only (load → features → regimes → save)
python pipeline.py --plot     # pipeline + plots (skips event study and signal eval)
python svd_eda.py             # regenerates SVB_features.csv from data/raw/svb_crsp_dsf.csv
```

There is no test suite, lint config, or package metadata (no `pyproject.toml`/`requirements.txt`). Dependencies are pulled from the user's environment: `pandas`, `numpy`, `scipy`, `matplotlib`. `data.py` additionally imports `psycopg2` and the parent `sif.configs` package, but it is unused by the analysis path (see "Stale code" below).

## Architecture

This is a **single-stock case study** (SVB / PERMNO 11786, Jan 2022 – Mar 2023) — not a cross-sectional factor library yet. The pipeline is a one-shot script, not a service.

### Data flow

```
data/raw/svb_crsp_dsf.csv    (CRSP daily stock file from WRDS — committed)
   │
   │  svd_eda.py             (one-time EDA + feature staging)
   ▼
SVB_features.csv             (298 rows × 17 cols — actual pipeline input)
   │
   │  pipeline.load_svb_features → components.compute_all_components
   ▼
daily DataFrame with iam_composite + iam_lite + ~14 components
   │
   ├──► events.run_event_study      (CAR, early-warning t-tests, lead-lag)
   ├──► backtests.run_signal_evaluation  (predictive regressions, Granger, PCA)
   └──► plots.generate_all_plots    (PNGs into plots/)
        │
        ▼
   data/out/SVB_IAM_*.csv
```

`run_analysis.py` is the orchestrator that calls all four phases in order. Each phase module is also independently importable.

### Module responsibilities

- **`config.py`** — frozen `Config` dataclass with paths, the SVB PERMNO, the analysis window, and the `collapse_dates` tuple (`2023-03-08/09/10`) used as event-study anchors and plot vertical lines.
- **`components.py`** — pure feature functions (Amihud, Corwin-Schultz, Roll, Kyle's Lambda, abnormal volume, realized vol, etc.). `compute_all_components(df)` is the single entry point that adds all derived columns. Composite construction lives in `composite_iam()`: equal-weighted rolling **z-scores** of constituent series, with a "≥ half the components must be non-NaN" validity mask.
- **`pipeline.py`** — loads `SVB_features.csv`, calls `compute_all_components`, classifies each day into `low_vol`/`normal`/`high_vol` via terciles of `rvol_20d`, runs CUSUM structural-break detection on `iam_composite`, aggregates to monthly, and writes four CSVs to `data/out/`.
- **`events.py`** — event-study windows around `2023-03-08`, mean-adjusted CAR with the estimation window ending `2023-01-01`, and pre-vs-baseline t-tests for "early warning" signal elevation.
- **`backtests.py`** — forward-return regressions at horizons 1/2/3/5/10/20 days, Granger causality, rolling IC/hit-rate, and a 6-component PCA. Despite the name, this is **not** a portfolio backtest — it's single-stock signal evaluation.
- **`plots.py`** — `generate_all_plots(daily, monthly, breaks, event_results=None)`. Writes PNGs into `plots/`. The numbered `01_*.png` … `15_*.png` plots are leftovers from `svd_eda.py`; the named plots (`iam_dashboard.png`, `early_warning_signals.png`, etc.) come from this module.

### Two composite signals

Both are built by `composite_iam()` in `components.py`:

- **`iam_composite`** — full version, requires bid/ask quote data: `{amihud_20d, qspread_pct, cs_spread_20d, abn_vol, rvol_20d, kyle_lambda}`.
- **`iam_lite`** — OHLCV-only fallback for cross-sectional extension: `{amihud_20d, rvol_20d, abn_vol, roll_spread}`.

Higher z-score → more information asymmetry → predicted lower forward returns. When extending to other tickers, `iam_lite` is the path that does not require WRDS quote data.

### Conventions worth knowing

- **Dates as strings** in `Config` and event functions, parsed to `pd.Timestamp` at use-site.
- **Rolling windows are mostly 20 days** with `min_periods=window` (strict) — features are NaN until the window fills, which is intentional and downstream code masks accordingly.
- **`EPS = 1e-12`** is used everywhere as a denominator stabilizer; preserve it when adding new ratio features.
- **Z-scoring is rolling, not full-sample** (`window=60`, `min_periods=20`) so signals are realistically computable in a streaming setting.
- **`amihud_rolling` uses median, not mean** — preserve robustness when adding similar features.
- Plots use `matplotlib.use("Agg")` (non-interactive) — don't switch to an interactive backend; the scripts are meant to run headless.

## Stale code / placeholders

- `data.py` is marked `# USELESS ATM` and depends on the parent `sif.configs` and `psycopg2`. `__init__.py` re-exports `load_equity_panel` from it, so importing this package as `from information_asymmetry_measure import ...` will fail outside the SIF monorepo. The actual analysis runs scripts directly (`python run_analysis.py`) and does not go through `__init__.py`.
- `backtests/`, `integration/`, `microstructure/` are empty placeholder directories — not where the code lives. The actual `backtests.py` is at the project root.
- `debug_iam_data.py` and `config.p` are scratch/debug artifacts; don't treat them as part of the pipeline.
- `plots/01_*.png` … `15_*.png` come from `svd_eda.py`, not `plots.py`. The two sets coexist in the same directory.
