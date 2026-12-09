"""
Full-factorial grid over the gp alpha's levers, scored for ROBUSTNESS rather than peak Sharpe.

For every combination we record the full-sample Sharpe plus the pieces that expose overfitting:
Sharpe in each half (2010-12 / 2013-15), the worst calendar year, the number of positive years,
and a neighbourhood score (mean Sharpe of all configs that differ in at most one lever).
We then compute each lever's MAIN EFFECT: its average impact on Sharpe holding everything else
fixed, and the fraction of those paired comparisons where it helped. A lever worth keeping helps
in most cells of the grid, not just in the best one.

    OMP_NUM_THREADS=1 ~/sif/venv/bin/python grid_search.py [processes]

Each worker holds its own copy of the data (~1.1 GB). 4 workers take ~20 min; 10 workers
finish in ~8 min but need ~11 GB free, which exhausted a 26 GB Mac alongside Chrome.

Outputs: grid_results_raw.csv and grid_returns.csv (saved first), then grid_results.csv and
grid_main_effects.csv from the analysis.  `grid_search.py analyze` re-runs only the analysis.
"""
import itertools
import multiprocessing as mp
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings('ignore')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))   # repo root, so `import sif` works from this folder
sys.path.insert(0, HERE)                    # this folder first, so gp_alpha resolves here
from gp_alpha import Alpha                                   # noqa: E402
from run_backtest import stats                               # noqa: E402
from experiments import CACHE_LAB                            # noqa: E402
from sif.siftools.backtesters import full_backtesters as fb  # noqa: E402

LEVERS = {
    'w_trend':         [0.0, 1.0],
    'pct':             [0.05, 0.10],
    'inv_vol_sizing':  [False, True],
    'book_mom':        [0.0, 0.2, 0.3],
    'rnd_addback':     [False, True],
    'rebalance_every': [21, 42],
    'vol_target':      [None, 0.04],
}
H1_END = pd.Timestamp('2012-12-31')

BT = None   # loaded once in the parent, inherited by forked workers


def _label(kw):
    return ' '.join(f'{k}={v}' for k, v in kw.items())


def _run(kw):
    a = Alpha('trend', name=_label(kw), **kw)
    r, h = BT.backtest(a, progress_bar=False)
    return kw, r.astype(float), stats(r, h)


def sharpe(r):
    r = r.dropna()
    return r.mean() / r.std() * np.sqrt(252) if r.std() else np.nan


def analyze(results, returns):
    df = pd.DataFrame(results).T          # configs as rows
    # CSV round-trips turn None into NaN; normalise so 'None' compares equal to the lever level
    df[list(LEVERS)] = df[list(LEVERS)].astype(object).where(df[list(LEVERS)].notna(), None)
    for c in ['sharpe', 'ann_return', 'ann_vol', 'max_drawdown', 'avg_daily_turnover']:
        df[c] = df[c].astype(float)
    rets = pd.DataFrame(returns)
    yearly = pd.DataFrame({y: g.apply(sharpe) for y, g in rets.groupby(rets.index.year)})  # config x year
    df['sharpe_h1'] = [sharpe(rets[c][:H1_END]) for c in df.index]
    df['sharpe_h2'] = [sharpe(rets[c][H1_END:]) for c in df.index]
    df['min_half'] = df[['sharpe_h1', 'sharpe_h2']].min(axis=1)
    df['worst_year'] = yearly.min(axis=1).reindex(df.index).values
    df['pos_years'] = (yearly > 0).sum(axis=1).reindex(df.index).values
    # neighbourhood: mean Sharpe over configs within Hamming distance 1 (incl. self)
    keys = list(LEVERS)
    settings = df[keys].astype(str)
    neigh = []
    for i in range(len(df)):
        dist = (settings != settings.iloc[i]).sum(axis=1)
        neigh.append(df.loc[dist <= 1, 'sharpe'].mean())
    df['neighbourhood'] = neigh
    # robust score: the number you would have believed before looking, not the best cell
    df['robust'] = df[['min_half', 'neighbourhood']].min(axis=1)

    # main effects: paired comparison of each lever level vs its first level, everything else fixed
    rows = []
    for k, levels in LEVERS.items():
        others = [o for o in keys if o != k]
        base = df[df[k].astype(str) == str(levels[0])].set_index(others)['sharpe']
        for lv in levels[1:]:
            alt = df[df[k].astype(str) == str(lv)].set_index(others)['sharpe']
            d = (alt - base.reindex(alt.index)).dropna()
            rows.append(dict(lever=k, level=f'{levels[0]} -> {lv}', mean_delta=d.mean(),
                             win_rate=(d > 0).mean(), n=len(d)))
    effects = pd.DataFrame(rows)
    return df, effects, yearly


RAW = os.path.join(HERE, 'grid_results_raw.csv')
RETS = os.path.join(HERE, 'grid_returns.csv')


def report(results, returns):
    df, effects, yearly = analyze(results, returns)
    df = df.sort_values('sharpe', ascending=False)
    df.to_csv(os.path.join(HERE, 'grid_results.csv'))
    effects.to_csv(os.path.join(HERE, 'grid_main_effects.csv'), index=False)
    show = ['sharpe', 'sharpe_h1', 'sharpe_h2', 'worst_year', 'pos_years', 'neighbourhood', 'robust',
            'ann_return', 'max_drawdown']
    print('\n=== top 15 by in-sample Sharpe ===')
    print(df[show].head(15).round(2).to_string())
    print('\n=== top 15 by robust score (min of weaker half, neighbourhood mean) ===')
    print(df.sort_values('robust', ascending=False)[show].head(15).round(2).to_string())
    print('\n=== main effects (mean Sharpe change from flipping one lever, everything else fixed) ===')
    print(effects.round(3).to_string(index=False))


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'analyze':
        # Re-run only the analysis on saved raw results (no backtests).
        raw = pd.read_csv(RAW, index_col=0)
        raw['vol_target'] = raw['vol_target'].where(raw['vol_target'].notna(), None)
        rets = pd.read_csv(RETS, index_col=0, parse_dates=True)
        report({k: row.to_dict() for k, row in raw.iterrows()}, {c: rets[c] for c in rets.columns})
        sys.exit(0)
    procs = int(sys.argv[1]) if len(sys.argv) > 1 else 4   # ~1.1 GB per worker
    BT = fb.FullSingleBacktester.from_local(CACHE_LAB)
    grid = [dict(zip(LEVERS, vals)) for vals in itertools.product(*LEVERS.values())]
    print(f'{len(grid)} configs on {procs} processes', flush=True)

    results, returns = {}, {}
    ctx = mp.get_context('fork')
    with ctx.Pool(procs) as pool:
        for i, (kw, r, st) in enumerate(pool.imap_unordered(_run, grid), 1):
            name = _label(kw)
            results[name] = {**kw, **st}
            returns[name] = r
            print(f'[{i:3d}/{len(grid)}] {st["sharpe"]:5.2f}  {name}', flush=True)

    # Save raw results BEFORE analysis so nothing is lost if the analysis step fails.
    pd.DataFrame(results).T.to_csv(RAW)
    pd.DataFrame(returns).to_csv(RETS)
    print(f'raw results saved to {RAW} and {RETS}', flush=True)
    report(results, returns)

