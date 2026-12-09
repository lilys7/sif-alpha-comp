"""
In-sample experiment grid for the gross profitability alpha: which levers move Sharpe?

Loads insample_2010_2015_pb.npy (built by run_baselines.py), attaches 'rnd' and 'industry'
on first run, and backtests each named configuration of gp_alpha.Alpha. Writes
experiments.csv sorted by Sharpe.

WARNING: every number here is in-sample. Treat the grid as a map of what matters,
not as a licence to pick the single best cell.

    ~/sif/venv/bin/python experiments.py            # round 1 grid
    ~/sif/venv/bin/python experiments.py round2     # stacked levers + smoothing
    ~/sif/venv/bin/python experiments.py round3     # multi-book combinations
"""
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
from run_baselines import CACHE_PB                           # noqa: E402
from sif.sifinfra import sif_utils as su                     # noqa: E402
from sif.siftools.backtesters import full_backtesters as fb  # noqa: E402

CACHE_LAB = os.path.join(HERE, 'insample_2010_2015_lab.npy')


def load_backtester():
    if os.path.exists(CACHE_LAB):
        return fb.FullSingleBacktester.from_local(CACHE_LAB)
    bt = fb.FullSingleBacktester.from_local(CACHE_PB)
    ret = bt.data['ret']
    tickers = list(ret.columns)
    if 'rnd' not in bt.data:
        print('Pulling rnd ...')
        rnd = su.get_data_main(['rnd'], ret.index[0], ret.index[-1], tickers)['rnd']
        bt.add_factor(rnd.reindex(index=ret.index, columns=ret.columns).ffill(), 'rnd')
    if 'industry' not in bt.data:
        print('Pulling industry ...')
        ind = su.get_data_main(['industry'], ret.index[0], ret.index[-1], tickers)['industry']
        bt.data['industry'] = ind.reindex(tickers)    # ticker-indexed Series, like 'sector'
        bt.factors.append('industry')
    bt.save_local(CACHE_LAB)
    print('saved', CACHE_LAB)
    return bt


# name -> Alpha kwargs. 'trend' mode (gpa + trend) is the reference point.
CONFIGS = {
    # reference
    'ref: trend':                     dict(mode='trend'),
    # 1. component weights
    'trend 0.5':                      dict(mode='trend', w_trend=0.5),
    'trend 2.0':                      dict(mode='trend', w_trend=2.0),
    'vol -0.25':                      dict(mode='trend', w_vol=-0.25),
    'vol -0.5':                       dict(mode='trend', w_vol=-0.5),
    # 2. momentum overlay
    'mom 0.5':                        dict(mode='trend', w_mom=0.5),
    'mom 1.0':                        dict(mode='trend', w_mom=1.0),
    # 3. R&D add-back
    'rnd addback':                    dict(mode='trend', rnd_addback=True),
    'rnd addback + mom 0.5':          dict(mode='trend', rnd_addback=True, w_mom=0.5),
    # 4. grouping
    'industry groups':                dict(mode='trend', group_by='industry'),
    # 5. trend window
    'trend 126d':                     dict(mode='trend', trend_days=126),
    # 6. breadth
    'pct 0.05':                       dict(mode='trend', pct=0.05),
    'pct 0.15':                       dict(mode='trend', pct=0.15),
    'pct 0.20':                       dict(mode='trend', pct=0.20),
    'linear weights':                 dict(mode='trend', weighting='linear'),
    # 7. rebalance frequency
    'rebal 10d':                      dict(mode='trend', rebalance_every=10),
    'rebal 42d':                      dict(mode='trend', rebalance_every=42),
    'rebal 63d':                      dict(mode='trend', rebalance_every=63),
    # 8. inverse-vol sizing (use vol for risk, not as a signal)
    'inv-vol sizing':                 dict(mode='trend', inv_vol_sizing=True),
    'inv-vol + mom 0.5':              dict(mode='trend', inv_vol_sizing=True, w_mom=0.5),
    'inv-vol + mom 0.5 + pct 0.2':    dict(mode='trend', inv_vol_sizing=True, w_mom=0.5, pct=0.20),
    'inv-vol + mom 0.5 + rnd':        dict(mode='trend', inv_vol_sizing=True, w_mom=0.5, rnd_addback=True),
    'inv-vol + linear + mom 0.5':     dict(mode='trend', inv_vol_sizing=True, w_mom=0.5, weighting='linear'),
}

# Round 2: stack the best levers from round 1 and test trailing-year smoothing of gp/assets.
ROUND2 = {
    'ref: trend':                          dict(mode='trend'),
    'smooth 252':                          dict(mode='trend', gpa_smooth=252),
    'smooth 126':                          dict(mode='trend', gpa_smooth=126),
    'smooth 252, base':                    dict(mode='base', gpa_smooth=252),
    'pct 0.05 + inv-vol':                  dict(mode='trend', pct=0.05, inv_vol_sizing=True),
    'pct 0.05 + inv-vol + rebal 42':       dict(mode='trend', pct=0.05, inv_vol_sizing=True, rebalance_every=42),
    'smooth 252 + pct 0.05':               dict(mode='trend', gpa_smooth=252, pct=0.05),
    'smooth 252 + inv-vol':                dict(mode='trend', gpa_smooth=252, inv_vol_sizing=True),
    'smooth 252 + pct 0.05 + inv-vol':     dict(mode='trend', gpa_smooth=252, pct=0.05, inv_vol_sizing=True),
    'smooth + pct 0.05 + inv-vol + r42':   dict(mode='trend', gpa_smooth=252, pct=0.05, inv_vol_sizing=True,
                                                rebalance_every=42),
    'smooth + pct 0.05 + inv-vol + mom':   dict(mode='trend', gpa_smooth=252, pct=0.05, inv_vol_sizing=True,
                                                w_mom=0.5),
    'smooth + pct 0.05 + inv-vol + rnd':   dict(mode='trend', gpa_smooth=252, pct=0.05, inv_vol_sizing=True,
                                                rnd_addback=True),
}

# Round 3: combinations aimed at ~1.4. Base = trend mode, 5% tails, inverse-vol sizing.
_B = dict(mode='trend', pct=0.05, inv_vol_sizing=True)
ROUND3 = {
    'B: trend+5%+invvol':            dict(_B),
    'B + mom book .3':               dict(_B, book_mom=0.3),
    'B + ag book .3':                dict(_B, book_ag=0.3),
    'B + mom .25 + ag .25':          dict(_B, book_mom=0.25, book_ag=0.25),
    'B + mom .2 + ag .2':            dict(_B, book_mom=0.2, book_ag=0.2),
    'B + sector balance':            dict(_B, sector_balance=True),
    'B + voltarget 4%':              dict(_B, vol_target=0.04),
    'B + voltarget 3%':              dict(_B, vol_target=0.03),
    'B + mom .25 + ag .25 + secbal': dict(_B, book_mom=0.25, book_ag=0.25, sector_balance=True),
    'B + mom .25 + ag .25 + vt4':    dict(_B, book_mom=0.25, book_ag=0.25, vol_target=0.04),
    'B + mom .25 + ag .25 + vt3':    dict(_B, book_mom=0.25, book_ag=0.25, vol_target=0.03),
    'B + mom .25 + ag .25 + rnd':    dict(_B, book_mom=0.25, book_ag=0.25, rnd_addback=True),
    'B + mom .25 + ag .25 + r42':    dict(_B, book_mom=0.25, book_ag=0.25, rebalance_every=42),
    'B + mom .2 + ag .2 + rnd + vt4': dict(_B, book_mom=0.2, book_ag=0.2, rnd_addback=True, vol_target=0.04),
    'all: mom .25 ag .25 secbal vt4 rnd': dict(_B, book_mom=0.25, book_ag=0.25, sector_balance=True,
                                               vol_target=0.04, rnd_addback=True),
}


if __name__ == '__main__':
    which = sys.argv[1] if len(sys.argv) > 1 else 'round1'
    configs = {'round1': CONFIGS, 'round2': ROUND2, 'round3': ROUND3}[which]
    suffix = '' if which == 'round1' else '_' + which
    bt = load_backtester()
    rows, rets = {}, {}
    for name, kw in configs.items():
        a = Alpha(name=name, **{'pct': 0.10, 'book_mom': 0.0, 'rnd_addback': False, **kw})   # early defaults unless set
        r, h = bt.backtest(a, progress_bar=False)
        rows[name] = stats(r, h)
        rets[name] = r.astype(float)
        print(f'{name:32s} sharpe {rows[name]["sharpe"]:5.2f}  ret {rows[name]["ann_return"]:6.2%}  '
              f'vol {rows[name]["ann_vol"]:6.2%}  dd {rows[name]["max_drawdown"]:7.2%}', flush=True)
    table = pd.DataFrame(rows).T.sort_values('sharpe', ascending=False)
    table.to_csv(os.path.join(HERE, f'experiments{suffix}.csv'))
    pd.DataFrame(rets).to_csv(os.path.join(HERE, f'experiments_returns{suffix}.csv'))
    print('\n' + table.round(3).to_string())
