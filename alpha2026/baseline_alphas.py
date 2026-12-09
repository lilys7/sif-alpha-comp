"""
Baseline alphas built from the strategy families in the SIF "Trading Strategies" lecture.

Each baseline uses the SAME portfolio construction as gp_alpha.py so the comparison is
apples-to-apples: a sector-neutral z-score of one signal, long the top decile, short the
bottom decile, equal-weighted, dollar-neutral, rescored every 21 trading days.

    Momentum        12-1 month price momentum: buy recent winners, sell recent losers
    MeanReversion   1-month short-term reversal: buy recent losers, sell recent winners
    Value           book-to-market (1 / pb): buy cheap stocks, sell expensive ones
    EqualWeight     long-only, equal-weight universe (what plain market exposure earns)

Not implemented as cross-sectional baselines (the lecture's remaining two families):
    Statistical arbitrage needs pair selection / cointegration tests, not a single ranking.
    Event-driven needs event dates (earnings, mergers) that the SIF database does not carry.

In-sample only: 2010-01-01 to 2015-12-31.
"""
from sif.siftools.abstractalpha import AbstractAlpha


class _DecileAlpha(AbstractAlpha):
    """Shared construction. Subclasses implement signal(data, np, op) -> 1-D array
    where HIGHER means BUY."""
    universe_size = 500
    lookback = 252
    pct = 0.10
    rebalance_every = 21

    def __init__(self):
        super().__init__()
        self._last = None
        self._last_close = None

    def generate_day(self, day, data):
        import numpy as np
        import sif.siftools.operators as op

        close = data['close']
        universe_changed = (
            self._last_close is not None
            and not np.array_equal(close[-2], self._last_close, equal_nan=True)
        )
        if universe_changed:
            self.holdings_lock = None
        self._last_close = close[-1]

        if not self.lock_holdings(self.rebalance_every) and self._last is not None:
            return self._last

        sector = np.asarray(data['sector'])
        if sector.ndim == 2:
            sector = sector[-1]

        with np.errstate(divide='ignore', invalid='ignore'):
            sig = np.asarray(self.signal(data, np, op), dtype=float)
        sig = np.where(np.isfinite(sig), sig, np.nan)
        score = op.group_zscore(sig, sector)
        score = np.where(np.isfinite(score), score, 0.0)

        n = score.shape[0]
        k = max(1, int(n * self.pct))
        order = np.argsort(score)
        holdings = np.zeros(n)
        holdings[order[-k:]] = 1.0
        holdings[order[:k]] = -1.0
        self._last = op.weight(holdings)
        return self._last

    def signal(self, data, np, op):
        raise NotImplementedError


class Momentum(_DecileAlpha):
    """12-1 momentum: return from 12 months ago to 1 month ago (skip the last month)."""
    name = 'baseline_momentum'
    factor_list = ['close', 'sector']

    def signal(self, data, np, op):
        close = data['close']
        return close[-22] / close[0] - 1.0


class MeanReversion(_DecileAlpha):
    """Short-term reversal: buy last month's losers, sell last month's winners."""
    name = 'baseline_mean_reversion'
    factor_list = ['close', 'sector']

    def signal(self, data, np, op):
        close = data['close']
        return -(close[-1] / close[-22] - 1.0)


class Value(_DecileAlpha):
    """Value: book-to-market = 1 / price-to-book. Cheap (high B/M) is good."""
    name = 'baseline_value'
    factor_list = ['close', 'sector', 'pb']

    def signal(self, data, np, op):
        pb = data['pb'][-1]
        pb = np.where(pb > 0, pb, np.nan)      # negative book value is not "cheap"
        return 1.0 / pb


class EqualWeight(AbstractAlpha):
    """Long-only equal weight across the universe. Not from the lecture; included so the
    long-short baselines can be read against plain market exposure."""
    name = 'baseline_equal_weight'
    universe_size = 500
    lookback = 2
    factor_list = ['close']

    def generate_day(self, day, data):
        import numpy as np
        n = data['close'].shape[1]
        return np.full(n, 1.0 / n)


ALL_BASELINES = [Momentum, MeanReversion, Value, EqualWeight]
