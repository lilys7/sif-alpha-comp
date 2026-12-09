"""
Backtest the three versions (base / trend / full) in-sample 2010-2015,
print stats, save returns and a comparison chart.

Run from the repo root (needs an env with sif's dependencies, e.g. ~/sif/venv):
    cd ~/sif-alpha-comp/alpha2026
    ~/sif/venv/bin/python run_backtest.py
"""
import datetime, os, sys
import numpy as np, pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))   # repo root, so `import sif` works from this folder
sys.path.insert(0, HERE)                    # this folder first, so gp_alpha resolves here
from gp_alpha import Alpha
from sif.siftools.backtesters import full_backtesters as fb

CACHE = os.path.join(HERE, 'insample_2010_2015.npy')


def stats(r, h):
    r = r.astype(float).dropna()
    ann_ret = r.mean() * 252
    ann_vol = r.std() * np.sqrt(252)
    cum = r.cumsum()
    dd = (cum - cum.cummax()).min()
    turn = h.astype(float).fillna(0).diff().abs().sum(axis=1).mean()
    return dict(ann_return=ann_ret, ann_vol=ann_vol,
                sharpe=ann_ret / ann_vol if ann_vol else np.nan,
                max_drawdown=dd, avg_daily_turnover=turn)


if __name__ == '__main__':
    probe = Alpha('full')
    if os.path.exists(CACHE):
        bt = fb.FullSingleBacktester.from_local(CACHE)
    else:
        bt = fb.FullSingleBacktester(
            start_date=datetime.datetime(2010, 1, 1),
            end_date=datetime.datetime(2015, 12, 31),   # IN-SAMPLE ONLY
            universe_rebalance_dates=[(1, 1), (4, 1), (7, 1), (10, 1)],
            max_lookback=probe.lookback,
            universe_size=probe.universe_size,
            factors=probe.factor_list,
        )
        bt.save_local(CACHE)       # slow the first time, instant afterwards

    all_returns = {}
    for mode in ['base', 'trend', 'full']:
        print(f'\n=== {mode} ===')
        returns, holdings = bt.backtest(Alpha(mode, pct=0.10, book_mom=0.0, rnd_addback=False))   # early versions: 10% tails, one book, no R&D
        all_returns[mode] = returns.astype(float)
        for k, v in stats(returns, holdings).items():
            print(f'{k:20s}: {v:.3%}' if 'sharpe' not in k else f'{k:20s}: {v:.2f}')

    df = pd.DataFrame(all_returns)
    df.to_csv(os.path.join(HERE, 'returns_all.csv'))
    df.cumsum().plot(figsize=(12, 7), title='Gross profitability alpha, in-sample 2010-2015')
    plt.ylabel('cumulative return')
    plt.savefig(os.path.join(HERE, 'comparison.png'), dpi=120, bbox_inches='tight')
    print('\nsaved returns_all.csv and comparison.png')
