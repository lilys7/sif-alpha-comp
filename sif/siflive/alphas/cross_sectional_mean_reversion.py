"""
Cross-Sectional Mean Reversion Alpha

Signal: within each sector, stocks tend to move together over short windows.
When a stock dramatically over- or under-performs its sector peers (high z-score),
it is likely to revert. Short the over-performers, long the under-performers.

Holdings change the decisions in three concrete ways:
  1. Entry vs exit thresholds: enter at |z| > ENTRY_Z, exit only when |z| < EXIT_Z.
     This prevents constant churn near the signal boundary.
  2. Conviction sizing: position size scales with |z-score| magnitude, so a widening
     spread increases the position rather than doing nothing.
  3. Stop-loss: if unrealized P&L on a position exceeds STOP_LOSS_PCT, close it
     regardless of signal — the mean reversion may not be happening.
"""

import numpy as np

from sif.siftools.abstractalpha import HoldingsAwareAlpha


class CrossSectionalMeanReversion(HoldingsAwareAlpha):
    name = "cross_sectional_mean_reversion"
    lookback = 15           # trading days of history to load (need RETURN_WINDOW + buffer)
    universe_size = 2184   # mega + large + mid cap (excludes small/micro/nano)
    factor_list = ['close', 'sector']
    portfolio_id = 1

    # Signal parameters
    RETURN_WINDOW = 10      # days over which to compute each stock's return
    ENTRY_Z = 2.0           # open a new position when |z-score| crosses this
    EXIT_Z = 0.5            # close an existing position when |z-score| falls below this
    MIN_SECTOR_SIZE = 5     # minimum peers needed for a meaningful z-score

    # Risk / sizing parameters
    STOP_LOSS_PCT = 0.05    # close position if unrealized loss exceeds 5% of position value
    MAX_POSITION = 0.02     # max 2% of portfolio per stock (long or short)
    Z_SCALE = 3.0           # z-score at which position reaches MAX_POSITION

    def generate_day(self, day, data, positions):
        """
        Args:
            day:       int (0 for live)
            data:      {'close': ndarray(lookback, universe_size),
                        'sector': ndarray(lookback, universe_size)}
            positions: Dict[str, Position] — live Alpaca positions keyed by ticker.
                       Absent ticker = not held.
        Returns:
            ndarray of shape (universe_size,) — target weights.
        """
        close = data['close']       # (lookback, universe_size)
        sector = data['sector']     # (lookback, universe_size) — same value every row

        n = self.universe_size
        weights = np.zeros(n)

        # ── 1. Compute RETURN_WINDOW returns ────────────────────────────────
        last_price = close[-1]
        start = close[-self.RETURN_WINDOW - 1]
        end = last_price
        with np.errstate(invalid='ignore', divide='ignore'):
            returns = np.where(start != 0, (end - start) / start, np.nan)

        # Zero out any stock priced below MIN_STOCK_PRICE so they never receive
        # a signal. Sub-$1 stocks are almost always hard-to-borrow (no shorting)
        # and generate absurd share counts for even a small dollar allocation.
        price_mask = last_price < self.MIN_STOCK_PRICE
        returns[price_mask] = np.nan

        # ── 2. Compute per-sector z-scores ──────────────────────────────────
        sectors = sector[-1]        # 1-D array of sector labels, one per stock
        z_scores = np.full(n, np.nan)

        for sec in set(s for s in sectors if isinstance(s, str) and s != ''):
            mask = sectors == sec
            peer_returns = returns[mask]
            valid = peer_returns[np.isfinite(peer_returns)]
            if len(valid) < self.MIN_SECTOR_SIZE:
                continue
            mu = valid.mean()
            sigma = valid.std()
            if sigma == 0:
                continue
            z_scores[mask] = np.where(
                np.isfinite(peer_returns),
                (peer_returns - mu) / sigma,
                np.nan,
            )

        # ── 3. Determine target weight per stock ────────────────────────────
        # Caller supplies tickers list aligned to the universe, but generate_day
        # doesn't receive it directly. We rely on runner passing positions keyed
        # by ticker — we'll need to match by index when runner gives us the list.
        # For now, positions is Dict[str, Position]; we iterate by index using
        # the tickers that runner built (same order as the data arrays).
        # Runner doesn't pass tickers here, so we access positions by checking
        # which universe indices correspond to held tickers. The alpha receives
        # the full positions dict and can compare by symbol when given a ticker
        # list. Since runner doesn't pass tickers into generate_day, we store
        # universe_tickers on self during the run — see note at bottom.
        tickers = getattr(self, '_universe_tickers', [None] * n)

        for i in range(n):
            z = z_scores[i]
            if not np.isfinite(z):
                continue

            ticker = tickers[i] if i < len(tickers) else None
            pos = positions.get(ticker) if ticker else None

            if pos is None:
                # ── No current position — entry logic ──────────────────────
                if z > self.ENTRY_Z:
                    raw = -(z / self.Z_SCALE)           # short
                    weights[i] = max(raw, -self.MAX_POSITION)
                elif z < -self.ENTRY_Z:
                    raw = abs(z) / self.Z_SCALE         # long
                    weights[i] = min(raw, self.MAX_POSITION)
                # else: no signal, stay flat

            elif pos.side == 'short':
                # ── Currently short ────────────────────────────────────────
                pnl_pct = pos.gain / abs(float(pos.value)) if float(pos.value) != 0 else 0
                if pnl_pct < -self.STOP_LOSS_PCT:
                    weights[i] = 0                      # stop-loss: close
                elif z < self.EXIT_Z:
                    weights[i] = 0                      # signal reverted: exit
                else:
                    raw = -(z / self.Z_SCALE)           # stay / size up
                    weights[i] = max(raw, -self.MAX_POSITION)

            elif pos.side == 'long':
                # ── Currently long ─────────────────────────────────────────
                pnl_pct = pos.gain / abs(float(pos.value)) if float(pos.value) != 0 else 0
                if pnl_pct < -self.STOP_LOSS_PCT:
                    weights[i] = 0                      # stop-loss: close
                elif z > -self.EXIT_Z:
                    weights[i] = 0                      # signal reverted: exit
                else:
                    raw = abs(z) / self.Z_SCALE         # stay / size up
                    weights[i] = min(raw, self.MAX_POSITION)

        # ── 4. Dollar-neutralise (equal long and short exposure) ─────────────
        long_total = weights[weights > 0].sum()
        short_total = abs(weights[weights < 0].sum())

        if long_total > 0 and short_total > 0:
            if long_total > short_total:
                weights[weights > 0] *= short_total / long_total
            else:
                weights[weights < 0] *= long_total / short_total

        # ── 5. Safety check ─────────────────────────────────────────────────
        total_exposure = np.abs(weights).sum()
        if total_exposure > 1.0:
            weights /= total_exposure

        return weights
