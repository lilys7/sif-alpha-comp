"""
Gross profitability alpha for the 2026 SIF Alpha Competition.

Idea: own companies that turn what they own into profit, bet against companies
that don't (Novy-Marx 2013, "The Other Side of Value").

Core book, scored within sector:
    w_gpa * z(gp/assets) + w_trend * z(change in gp/assets) + w_vol * z(vol) + w_mom * z(12-1 momentum)
Long the top `pct`, short the bottom `pct`, dollar neutral, rescored every `rebalance_every` days.

Optional extra books, each built the same way from its own signal and mixed into the
holdings (book-level diversification, which worked where mixing scores did not):
    book_mom   12-1 month price momentum
    book_ag    low asset growth (Cooper, Gulen & Schill 2008): assets[-1]/assets[0] - 1, negated

Optional risk overlays:
    inv_vol_sizing  size each name by 1/vol (use volatility for risk, not as a signal)
    vol_target      scale the whole book down when its trailing realized vol exceeds this (annualized)
    sector_balance  make each sector dollar-neutral so no sector tilt leaks through

In-sample only: 2010-01-01 to 2015-12-31.

Submission = the no-argument default, Alpha(), the highest-Sharpe cell of the 192-config grid:
    mode 'trend' (z((gp + R&D)/assets) + z(change in gp/assets), within sector), 5% tails,
    equal weight, dollar neutral, rescored every 21 trading days, 80% of the book;
    the other 20% is a 12-1 month momentum book built the same way.
    Columns: gp, rnd, assets, close, sector.
    In-sample Sharpe 1.41 (2010-12: 1.18, 2013-15: 1.63), all six years positive.

Alpha(mode) reproduces the three early versions ('base', 'trend', 'full') and any keyword
overrides the mode's defaults; experiments.py and grid_search.py use that to sweep settings.
Alpha('trend', book_mom=0.0, rnd_addback=False) is the three-lever core (Sharpe 1.14), the
part of the result that holds in both halves of the sample; see README.md.
"""
from sif.siftools.abstractalpha import AbstractAlpha

_MODE_WEIGHTS = {
    'base':  dict(w_gpa=1.0, w_trend=0.0, w_vol=0.0),
    'trend': dict(w_gpa=1.0, w_trend=1.0, w_vol=0.0),
    'full':  dict(w_gpa=1.0, w_trend=1.0, w_vol=-1.0),
}


class Alpha(AbstractAlpha):
    def __init__(self, mode='trend', *, w_gpa=None, w_trend=None, w_vol=None, w_mom=0.0,
                 rnd_addback=True, pct=0.05, rebalance_every=21, group_by='sector',
                 trend_days=252, gpa_smooth=1, weighting='decile', inv_vol_sizing=False,
                 book_mom=0.2, book_ag=0.0, vol_target=None, sector_balance=False, name=None):
        super().__init__()
        if mode not in _MODE_WEIGHTS:
            raise ValueError(f"mode must be one of {list(_MODE_WEIGHTS)}")
        w = _MODE_WEIGHTS[mode]
        self.mode = mode
        self.w_gpa = w['w_gpa'] if w_gpa is None else w_gpa
        self.w_trend = w['w_trend'] if w_trend is None else w_trend
        self.w_vol = w['w_vol'] if w_vol is None else w_vol
        self.w_mom = w_mom
        self.rnd_addback = rnd_addback
        self.pct = pct                          # fraction long and fraction short
        self.rebalance_every = rebalance_every  # trading days between rescores
        self.group_by = group_by                # 'sector' or 'industry'
        self.trend_days = trend_days            # how far back the trend compares to
        self.gpa_smooth = gpa_smooth            # days to average gp/assets over (1 = latest quarter)
        self.weighting = weighting              # 'decile' (equal) or 'linear' (score-proportional)
        self.inv_vol_sizing = inv_vol_sizing    # scale position size by 1/vol
        self.book_mom = book_mom                # fraction of the book given to the momentum book
        self.book_ag = book_ag                  # fraction of the book given to the asset-growth book
        self.vol_target = vol_target            # annualized vol cap for the whole book, None = off
        self.sector_balance = sector_balance    # dollar-neutral within each sector
        self.name = name or f'gross_profitability_{mode}'
        self.lookback = 252
        self.universe_size = 500
        self.factor_list = ['gp', 'assets', 'close', group_by] + (['rnd'] if rnd_addback else [])
        self._last = None                       # cached (unscaled) holdings between rescores
        self._last_close = None                 # last close row seen, to detect universe changes

    # ------------------------------------------------------------------ helpers
    def _tails(self, score, np, op):
        """Score vector -> dollar-neutral holdings (equal-weight tails or linear)."""
        score = np.where(np.isfinite(score), score, 0.0)
        if self.weighting == 'linear':
            return score.copy()
        n = score.shape[0]
        k = max(1, int(n * self.pct))
        order = np.argsort(score)
        holdings = np.zeros(n)
        holdings[order[-k:]] = 1.0
        holdings[order[:k]] = -1.0
        return holdings

    def _book(self, score, vol, group, np, op):
        """One signal -> one normalized book (abs sum 1, sum 0), with risk overlays applied."""
        h = self._tails(score, np, op)
        if self.inv_vol_sizing:
            v = np.where(np.isfinite(vol) & (vol > 0), vol, np.nan)
            v = np.where(np.isnan(v), np.nanmedian(v), v)
            h = h / v
        if self.sector_balance:
            # remove each sector's net exposure so longs and shorts offset within the sector
            h = np.where(np.isfinite(h), h, 0.0)
            h = h - np.where(h != 0, op.group_mean(np.where(h != 0, h, np.nan), group), 0.0)
        return op.weight(h)

    # ------------------------------------------------------------------ main
    def generate_day(self, day, data):
        # All imports inside generate_day (needed if the alpha runs on the server)
        import numpy as np
        import sif.siftools.operators as op

        close = data['close']

        # If the trading universe was rebalanced since the last call, the cached
        # holdings refer to different tickers: force a rescore. Yesterday's last
        # close row must match today's second-to-last row when nothing changed.
        universe_changed = (
            self._last_close is not None
            and not np.array_equal(close[-2], self._last_close, equal_nan=True)
        )
        if universe_changed:
            self.holdings_lock = None
        self._last_close = close[-1]

        rets = op.ret(close)

        # Reuse last month's holdings until it's time to rescore
        if not self.lock_holdings(self.rebalance_every) and self._last is not None:
            return self._scale(self._last, rets, np)

        # Backtester gives sector as a 1-D per-ticker array; the live runner
        # broadcasts it to (lookback, universe_size). Accept both.
        group = np.asarray(data[self.group_by])
        if group.ndim == 2:
            group = group[-1]

        def z(x):
            x = np.where(np.isfinite(x), x, np.nan)
            return op.group_zscore(x, group)

        gp = data['gp']
        if self.rnd_addback:
            gp = gp + np.nan_to_num(data['rnd'])   # don't penalize firms that expense R&D

        with np.errstate(divide='ignore', invalid='ignore'):
            vol = np.nanstd(rets[-126:], axis=0)    # 6-month daily vol per name
            mom = close[-22] / close[0] - 1.0        # 12-1 momentum

            # ---- core gross profitability book
            gpa = gp / data['assets']
            gpa_now = gpa[-1]
            level = np.nanmean(gpa[-self.gpa_smooth:], axis=0) if self.gpa_smooth > 1 else gpa_now
            score = self.w_gpa * z(level)
            if self.w_trend:
                score = score + self.w_trend * z(gpa_now - gpa[-self.trend_days])
            if self.w_vol:
                score = score + self.w_vol * z(vol)
            if self.w_mom:
                score = score + self.w_mom * z(mom)
            holdings = (1.0 - self.book_mom - self.book_ag) * self._book(score, vol, group, np, op)

            # ---- extra books
            if self.book_mom:
                holdings = holdings + self.book_mom * self._book(z(mom), vol, group, np, op)
            if self.book_ag:
                ag = data['assets'][-1] / data['assets'][0] - 1.0
                holdings = holdings + self.book_ag * self._book(-z(ag), vol, group, np, op)

        self._last = op.weight(holdings)      # sum 0, abs sum 1
        return self._scale(self._last, rets, np)

    def _scale(self, holdings, rets, np):
        """Time-series vol targeting: shrink gross exposure when trailing realized vol is high."""
        if not self.vol_target:
            return holdings
        with np.errstate(invalid='ignore'):
            port = np.nansum(rets[-63:] * holdings, axis=1)
            realized = np.nanstd(port) * np.sqrt(252)
        if not np.isfinite(realized) or realized <= 0:
            return holdings
        return holdings * min(1.0, self.vol_target / realized)
