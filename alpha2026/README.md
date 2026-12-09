# Gross profitability alpha (2026 SIF Alpha Competition)

**Idea.** Own companies that turn their assets into gross profit and are getting better at it;
bet against the ones that don't. Scored within sector (Novy-Marx 2013, "The Other Side of Value").

**Submission** is the no-argument default (in-sample 2010-01-01 to 2015-12-31, top-500 by market cap, quarterly universe):

```python
from gp_alpha import Alpha
alpha = Alpha()        # same as Alpha('trend', pct=0.05, book_mom=0.2, rnd_addback=True, rebalance_every=21)
```

| Metric | Value |
|---|---|
| Sharpe (full sample) | 1.41 |
| Sharpe 2010-12 / 2013-15 | 1.18 / 1.63 |
| Calendar years | all 6 positive; worst 2010 at 0.52 |
| Ann. return / vol / max drawdown | 6.1% / 4.4% / -5.6% |
| Turnover | ~3% of the book per day |
| Sharpe after 5 / 10 / 20 bps per $ traded | 1.32 / 1.23 / 1.06 |

Columns used: `gp`, `rnd`, `assets`, `close`, `sector`.

## What it does, once a month
1. Productivity = (gross profit + R&D) / total assets, z-scored within sector.
2. Trend = change in gp/assets over the past year, z-scored within sector. Score = sum of the two.
3. Long the top 5%, short the bottom 5%, equal weight, dollar neutral. This is 80% of the book.
4. The other 20% is a separate 12-1 month momentum book, same construction, for diversification.
5. Hold 21 trading days, rescore. Cached holdings are rebuilt early if the universe changes.

## Files
| File | Purpose |
|---|---|
| `gp_alpha.py` | **The deliverable.** One `Alpha` class; every lever is a constructor keyword, defaults are the submission. |
| `presentation.ipynb` | The presentation. Imports `Alpha`, charts baselines, main effects, half-split and the result from the saved CSVs, and re-runs the submission live from the cache. Needs a kernel with sif's deps: `~/sif/venv/bin/python -m pip install ipykernel && ~/sif/venv/bin/python -m ipykernel install --user --name sif`. |
| `baseline_alphas.py` | Lecture-strategy baselines (momentum, mean reversion, value, equal weight). |
| `run_backtest.py` | Builds the data cache from the SIF database (~20 min first time) and runs the early base/trend/full versions (10% tails). |
| `run_baselines.py` | Baselines vs the three early gp versions -> `baseline_stats.csv`, `baseline_comparison.png`. |
| `experiments.py` | Three rounds of single-lever and stacked experiments -> `experiments*.csv`. |
| `grid_search.py` | Full 192-config factorial grid with robustness scoring -> `grid_results.csv`, `grid_main_effects.csv`. |
| `WRITEUP.md` | Plain-language account of the strategy, the search and the decision. |

## Reproduce
Needs an environment with sif's dependencies (e.g. `~/sif/venv`) and access to the SIF Postgres database.
```bash
cd ~/sif-alpha-comp/alpha2026
~/sif/venv/bin/python run_backtest.py            # builds insample_2010_2015.npy, then runs 3 early versions
~/sif/venv/bin/python run_baselines.py           # adds pb to the cache, runs baselines
~/sif/venv/bin/python experiments.py             # round 1 (also: round2, round3); builds the lab cache
OMP_NUM_THREADS=1 ~/sif/venv/bin/python grid_search.py 4   # ~13 min, ~1.1 GB per worker
~/sif/venv/bin/python grid_search.py analyze     # re-print tables from saved results
```
The `.npy` caches and the daily-return CSVs are gitignored (large, regenerable).

## How the config was chosen, and what the checks say
Seven levers were crossed into 192 configs. The submission is the highest-Sharpe cell. It also has the highest
neighbourhood score (mean Sharpe of every config one lever away = 1.29), so it sits on a plateau rather than a spike.

Each lever was also judged by its *main effect*: across every pair of configs that differ only in that lever, the
average change in Sharpe and how often it is positive, on the full sample and on each half separately.

| Lever flipped | Full sample | 2010-12 | 2013-15 |
|---|---|---|---|
| 5% tails instead of 10% | +0.30, wins 100% | +0.36, 90% | +0.26, 88% |
| Trend term on | +0.20, 89% | +0.23, 75% | +0.17, 79% |
| Monthly instead of bi-monthly rescore | +0.09, 97% | +0.10, 80% | +0.09, 81% |
| Momentum book 20% | +0.10, 94% | **-0.10, 12%** | +0.31, 100% |
| R&D add-back | -0.03, 38% overall; +0.14, 100% given trend and 5% tails | -0.09, 27% | +0.03, 50% |
| Inverse-vol sizing | -0.03, 43% | +0.14, 81% | **-0.19, 10%** |
| Vol target 4% | +0.00, 51% | 0.00, 32% | +0.01, 62% |

Three levers (5% tails, trend, monthly) hold in both halves; together they make the core, `Alpha('trend',
book_mom=0.0, rnd_addback=False)`, Sharpe 1.14 (1.11 / 1.17). The momentum book and the R&D add-back lift the
full-sample Sharpe to 1.41 but do their work in 2013-15. Across the 192 configs the rank correlation between
first-half and second-half Sharpe is 0.02, and the ten best configs on 2010-12 (mean 1.47) average 0.79 on 2013-15.
So the 1.41 should be read with a wide error bar; the 1.14 core is the part of it we would expect to persist.
Low-vol as a score term (from the original notes) was dropped early: it made the book short-beta and cut Sharpe to 0.19.
