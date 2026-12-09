"""
Backtest the lecture-strategy baselines (baseline_alphas.py) and the three gross
profitability modes (gp_alpha.py) on the same in-sample cache, 2010-2015.

Reuses insample_2010_2015.npy from run_backtest.py. The Value baseline needs 'pb', which
that cache does not hold, so on first run this pulls only 'pb' for the cached tickers,
attaches it with add_factor, and saves insample_2010_2015_pb.npy for later runs.

    cd ~/sif-alpha-comp/alpha2026
    ~/sif/venv/bin/python run_baselines.py
"""
import os
import sys
import warnings

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

warnings.filterwarnings('ignore', category=FutureWarning)
warnings.filterwarnings('ignore', category=DeprecationWarning)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))   # repo root, so `import sif` works from this folder
sys.path.insert(0, HERE)                    # this folder first, so gp_alpha resolves here
from baseline_alphas import ALL_BASELINES          # noqa: E402
from gp_alpha import Alpha                          # noqa: E402
from run_backtest import CACHE, stats               # noqa: E402
from sif.sifinfra import sif_utils as su            # noqa: E402
from sif.siftools.backtesters import full_backtesters as fb  # noqa: E402

CACHE_PB = os.path.join(HERE, 'insample_2010_2015_pb.npy')


def load_backtester():
    if os.path.exists(CACHE_PB):
        return fb.FullSingleBacktester.from_local(CACHE_PB)
    if not os.path.exists(CACHE):
        raise SystemExit(f'{CACHE} not found: run run_backtest.py first to build the data cache')
    bt = fb.FullSingleBacktester.from_local(CACHE)
    if 'pb' not in bt.data:
        ret = bt.data['ret']
        print('Pulling pb for', ret.shape[1], 'tickers ...')
        pb = su.get_data_main(['pb'], ret.index[0], ret.index[-1], list(ret.columns))['pb']
        pb = pb.reindex(index=ret.index, columns=ret.columns).ffill()
        bt.add_factor(pb, 'pb')
        bt.save_local(CACHE_PB)
        print('saved', CACHE_PB)
    return bt


if __name__ == '__main__':
    bt = load_backtester()

    alphas = [cls() for cls in ALL_BASELINES] + [Alpha(m, pct=0.10, book_mom=0.0, rnd_addback=False) for m in ('base', 'trend', 'full')]   # early versions
    rows, all_returns = {}, {}
    for a in alphas:
        print(f'\n=== {a.name} ===')
        returns, holdings = bt.backtest(a, progress_bar=False)
        all_returns[a.name] = returns.astype(float)
        rows[a.name] = stats(returns, holdings)
        for k, v in rows[a.name].items():
            print(f'{k:20s}: {v:.3%}' if 'sharpe' not in k else f'{k:20s}: {v:.2f}')

    table = pd.DataFrame(rows).T
    table.to_csv(os.path.join(HERE, 'baseline_stats.csv'))
    df = pd.DataFrame(all_returns)
    df.to_csv(os.path.join(HERE, 'baseline_returns.csv'))
    print('\n' + table.round(3).to_string())

    ax = df.cumsum().plot(figsize=(12, 7), title='Baselines vs gross profitability alpha, in-sample 2010-2015')
    ax.set_ylabel('cumulative return')
    plt.savefig(os.path.join(HERE, 'baseline_comparison.png'), dpi=120, bbox_inches='tight')
    print('saved baseline_stats.csv, baseline_returns.csv, baseline_comparison.png')
