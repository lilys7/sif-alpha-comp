"""
Example live trading alpha — 1-month momentum, equal-weight top N.

Drop your alpha in this folder, then point run_alpha.py at it.
"""

import numpy as np

from sif.siftools.abstractalpha import AbstractAlpha


class ExampleMomentumAlpha(AbstractAlpha):
    name = "example_momentum"
    lookback = 21          # trading days of history needed
    universe_size = 500    # number of tickers to consider
    factor_list = ['close']
    portfolio_id = 1       # Alpaca portfolio key index in db_config

    TOP_N = 20             # number of positions to hold
    WEIGHT = 1.0 / TOP_N  # equal weight

    def generate_day(self, day, data):
        """
        Rank tickers by 1-month return, go equal-weight long the top N.

        data['close'] has shape (lookback, universe_size).
        Returns a universe_size weight vector.
        """
        close = data['close']  # (lookback, universe_size)

        # 1-month return: last close vs first close in the window
        returns = (close[-1] - close[0]) / np.where(close[0] != 0, close[0], np.nan)

        weights = np.zeros(self.universe_size)
        valid = np.where(np.isfinite(returns))[0]
        if len(valid) == 0:
            return weights

        top_n = valid[np.argsort(returns[valid])[-self.TOP_N:]]
        weights[top_n] = self.WEIGHT
        return weights


# ---------------------------------------------------------------------------
# Example: alpha that uses previous holdings to avoid turnover
# ---------------------------------------------------------------------------

class ExampleHoldingsAwareAlpha(AbstractAlpha):
    """
    Same momentum strategy but adds 'holdings' to factor_list so the runner
    injects today's Alpaca positions. The alpha can then compare target vs
    current and reduce unnecessary turnover.
    """

    name = "example_holdings_aware"
    lookback = 21
    universe_size = 500
    factor_list = ['close', 'holdings']
    portfolio_id = 1

    TOP_N = 20
    WEIGHT = 1.0 / TOP_N

    def generate_day(self, day, data):
        close = data['close']       # (lookback, universe_size)
        holdings = data['holdings'][-1]  # (universe_size,) — current weights from Alpaca

        returns = (close[-1] - close[0]) / np.where(close[0] != 0, close[0], np.nan)

        weights = np.zeros(self.universe_size)
        valid = np.where(np.isfinite(returns))[0]
        if len(valid) == 0:
            return weights

        top_n = set(valid[np.argsort(returns[valid])[-self.TOP_N:]])

        for i in range(self.universe_size):
            if i in top_n:
                weights[i] = self.WEIGHT
            # Keep existing position if it just missed the top N (reduce churn)
            elif holdings[i] > 0 and i in set(valid[np.argsort(returns[valid])[-int(self.TOP_N * 1.2):]]):
                weights[i] = self.WEIGHT

        # Re-normalise so weights sum to 1.0
        total = weights.sum()
        if total > 0:
            weights /= total

        return weights
