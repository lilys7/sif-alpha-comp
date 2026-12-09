# Gross profitability alpha (2026 SIF Alpha Competition)

**Idea.** Own companies that turn their assets into gross profit and are getting better at it;
bet against the ones that don't. Scored within sector (Novy-Marx 2013, "The Other Side of Value").

**Submission config** (in-sample 2010-01-01 to 2015-12-31, top-500 by market cap, quarterly universe):

```python
from gp_alpha import Alpha
alpha = Alpha('trend', pct=0.05, book_mom=0.2, rnd_addback=True, rebalance_every=21)
```

| Metric | Value |
|---|---|
| Sharpe (full sample) | 1.41 |
| Sharpe 2010-12 / 2013-15 | 1.18 / 1.63 |
| Worst calendar year | 0.52 (2010), all 6 years positive |
| Ann. return / max drawdown | 6.1% / -5.6% |

Columns used: `gp`, `rnd`, `assets`, `close`, `sector`.

## What it does, once a month
1. Productivity = (gross profit + R&D) / total assets, z-scored within sector.
2. Trend = change in gp/assets over the past year, z-scored within sector. Score = sum of the two.
3. Long the top 5%, short the bottom 5%, equal weight, dollar neutral.
4. 20% of the book is a separate 12-1 month momentum book (same construction) for diversification.
5. Hold 21 trading days, rescore. Cached holdings are rebuilt early if the universe changes.

## Files
| File | Purpose |
|---|---|
| `gp_alpha.py` | **The deliverable.** One `Alpha` class; every lever is a constructor keyword. |
| `presentation.ipynb` | The presentation. Imports `Alpha`, charts baselines, main effects, half-split and the result from the saved CSVs, and re-runs the submission live from the cache. Needs a kernel with sif's deps: `~/sif/venv/bin/python -m pip install ipykernel && ~/sif/venv/bin/python -m ipykernel install --user --name sif`. |
| `baseline_alphas.py` | Lecture-strategy baselines (momentum, mean reversion, value, equal weight). |
| `run_backtest.py` | Builds the data cache from the SIF database (~20 min first time) and runs base/trend/full. |
| `run_baselines.py` | Baselines vs the three gp modes -> `baseline_stats.csv`, `baseline_comparison.png`. |
| `experiments.py` | Three rounds of single-lever and stacked experiments -> `experiments*.csv`. |
| `grid_search.py` | Full 192-config factorial grid with robustness scoring -> `grid_results.csv`, `grid_main_effects.csv`. |

## Reproduce
Needs an environment with sif's dependencies (e.g. `~/sif/venv`) and access to the SIF Postgres database.
```bash
cd ~/sif-alpha-comp/alpha2026
~/sif/venv/bin/python run_backtest.py            # builds insample_2010_2015.npy, then runs 3 modes
~/sif/venv/bin/python run_baselines.py           # adds pb to the cache, runs baselines
~/sif/venv/bin/python experiments.py             # round 1 (also: round2, round3)
OMP_NUM_THREADS=1 ~/sif/venv/bin/python grid_search.py 4   # ~13 min, ~1.1 GB per worker
~/sif/venv/bin/python grid_search.py analyze     # re-print tables from saved results
```
The `.npy` caches and the daily-return CSVs are gitignored (large, regenerable).

## Robustness evidence (why this is not just the best grid cell)
Main effects across the grid, each lever flipped with everything else held fixed:

| Lever | Avg Sharpe change | Win rate |
|---|---|---|
| 5% tails instead of 10% | +0.30 | 100% |
| Trend term on | +0.20 | 89% |
| Momentum book 20% | +0.10 | 94% |
| Monthly instead of bi-monthly rebalance | +0.09 | 97% |
| R&D add-back | -0.03 overall, **+0.14 (100%) when trend on and 5% tails** |
| Inverse-vol sizing, vol target | ~0, coin flips -> left out |

The chosen config has the highest neighbourhood score in the grid (mean Sharpe of all configs one lever
away = 1.29), i.e. it sits on a plateau, not a spike. Low-vol as a score term (from the original notes) was
dropped: it made the book short-beta and cut Sharpe to 0.19.
