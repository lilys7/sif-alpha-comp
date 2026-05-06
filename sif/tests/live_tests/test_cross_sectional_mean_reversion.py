"""
Unit tests for CrossSectionalMeanReversion alpha.

No DB or Alpaca connection needed — all data is synthetic.
Run with:  pytest sif/tests/live_tests/test_cross_sectional_mean_reversion.py -v
"""

import numpy as np
import pytest

from sif.siflive.alphas.cross_sectional_mean_reversion import CrossSectionalMeanReversion
from sif.siflive.position import Position
from sif.siftools.abstractalpha import HoldingsAwareAlpha

UNIVERSE = 10   # small universe makes assertions easy to reason about


def make_alpha():
    alpha = CrossSectionalMeanReversion()
    alpha.universe_size = UNIVERSE
    # Point tickers at our fake universe so index → ticker lookup works
    alpha._universe_tickers = [f"T{i}" for i in range(UNIVERSE)]
    return alpha


def make_data(returns_override=None):
    """
    Builds a minimal data dict.
    - close: shape (15, UNIVERSE), prices rising uniformly by default
    - sector: all stocks in the same sector so z-scores are easy to predict
    """
    lookback = 15
    # Base prices 100..114 — flat trend so 10-day return is near 0 for all
    close = np.tile(np.arange(100, 100 + lookback, dtype=float), (UNIVERSE, 1)).T
    # Shape: (lookback, UNIVERSE)

    if returns_override is not None:
        # Inflate the last price for specific stocks to force desired returns
        # returns_override: dict {stock_index: desired_return}
        for idx, ret in returns_override.items():
            close[-1, idx] = close[-10 - 1, idx] * (1 + ret)

    sector = np.full((lookback, UNIVERSE), "Tech", dtype=object)
    return {"close": close, "sector": sector}


def make_position(ticker, side, value, gain):
    """Creates a Position with the fields the alpha cares about."""
    return Position(
        symbol=ticker,
        value=value,
        quantity=10,
        last_updated=None,
        buy_price=abs(value) / 10,
        current_price=abs(value) / 10 * (1 + gain / abs(value)),
        gain=gain,
        side=side,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Subclass detection
# ─────────────────────────────────────────────────────────────────────────────

def test_is_holdings_aware_subclass():
    alpha = CrossSectionalMeanReversion()
    assert isinstance(alpha, HoldingsAwareAlpha)


# ─────────────────────────────────────────────────────────────────────────────
# Entry logic
# ─────────────────────────────────────────────────────────────────────────────

def test_no_position_high_z_opens_short():
    """Stock with z > ENTRY_Z and no current position → short weight."""
    alpha = make_alpha()
    # Make stock 0 dramatically outperform its peers
    data = make_data({0: 0.20, 1: 0.01, 2: 0.01, 3: 0.01, 4: 0.01,
                      5: 0.01, 6: 0.01, 7: 0.01, 8: 0.01, 9: 0.01})
    weights = alpha.generate_day(0, data, {})
    assert weights[0] < 0, "Overbought stock should get a short (negative) weight"


def test_no_position_low_z_opens_long():
    """Stock with z < -ENTRY_Z and no current position → long weight."""
    alpha = make_alpha()
    # Make stock 0 dramatically underperform its peers
    data = make_data({0: -0.20, 1: 0.01, 2: 0.01, 3: 0.01, 4: 0.01,
                      5: 0.01, 6: 0.01, 7: 0.01, 8: 0.01, 9: 0.01})
    weights = alpha.generate_day(0, data, {})
    assert weights[0] > 0, "Oversold stock should get a long (positive) weight"


def test_no_position_neutral_z_stays_flat():
    """Stocks near z=0 with no position → no trade."""
    alpha = make_alpha()
    data = make_data()   # all flat — z-scores all near 0
    weights = alpha.generate_day(0, data, {})
    assert np.all(weights == 0), "No signal stocks should have zero weight"


# ─────────────────────────────────────────────────────────────────────────────
# Exit logic — signal reverted
# ─────────────────────────────────────────────────────────────────────────────

def test_short_position_exits_when_signal_reverts():
    """
    Holding a short, but z-score has reverted below EXIT_Z → weight = 0 (close).
    """
    alpha = make_alpha()
    # All stocks flat → z near 0, well below EXIT_Z=0.5 threshold for short exit
    data = make_data()
    positions = {"T0": make_position("T0", side="short", value=-1000, gain=50)}
    weights = alpha.generate_day(0, data, positions)
    assert weights[0] == 0, "Short should close when z-score reverts"


def test_long_position_exits_when_signal_reverts():
    """
    Holding a long, but z-score has reverted above -EXIT_Z → weight = 0 (close).
    """
    alpha = make_alpha()
    data = make_data()   # all flat → z near 0, above -EXIT_Z for long exit
    positions = {"T0": make_position("T0", side="long", value=1000, gain=50)}
    weights = alpha.generate_day(0, data, positions)
    assert weights[0] == 0, "Long should close when z-score reverts"


# ─────────────────────────────────────────────────────────────────────────────
# Stop-loss
# ─────────────────────────────────────────────────────────────────────────────

def test_short_position_stop_loss():
    """Short position with P&L < -5% → close regardless of signal."""
    alpha = make_alpha()
    # Stock 0 still overbought (signal still says short), but position lost 10%
    data = make_data({0: 0.20, 1: 0.01, 2: 0.01, 3: 0.01, 4: 0.01,
                      5: 0.01, 6: 0.01, 7: 0.01, 8: 0.01, 9: 0.01})
    positions = {"T0": make_position("T0", side="short", value=-1000, gain=-100)}  # -10% loss
    weights = alpha.generate_day(0, data, positions)
    assert weights[0] == 0, "Stop-loss should close the short even if signal persists"


def test_long_position_stop_loss():
    """Long position with P&L < -5% → close regardless of signal."""
    alpha = make_alpha()
    data = make_data({0: -0.20, 1: 0.01, 2: 0.01, 3: 0.01, 4: 0.01,
                      5: 0.01, 6: 0.01, 7: 0.01, 8: 0.01, 9: 0.01})
    positions = {"T0": make_position("T0", side="long", value=1000, gain=-100)}  # -10% loss
    weights = alpha.generate_day(0, data, positions)
    assert weights[0] == 0, "Stop-loss should close the long even if signal persists"


# ─────────────────────────────────────────────────────────────────────────────
# Sizing
# ─────────────────────────────────────────────────────────────────────────────

def test_position_size_capped_at_max():
    """No single position should exceed MAX_POSITION in absolute value."""
    alpha = make_alpha()
    data = make_data({0: 0.50, 1: -0.50, 2: 0.01, 3: 0.01, 4: 0.01,
                      5: 0.01, 6: 0.01, 7: 0.01, 8: 0.01, 9: 0.01})
    weights = alpha.generate_day(0, data, {})
    assert np.all(np.abs(weights) <= alpha.MAX_POSITION + 1e-9)


def test_total_exposure_never_exceeds_one():
    """Sum of absolute weights must stay ≤ 1.0 (portfolio.rebalance requirement)."""
    alpha = make_alpha()
    # Extreme returns on every stock to stress the cap
    overrides = {i: (0.30 if i % 2 == 0 else -0.30) for i in range(UNIVERSE)}
    data = make_data(overrides)
    weights = alpha.generate_day(0, data, {})
    assert np.abs(weights).sum() <= 1.0 + 1e-9


# ─────────────────────────────────────────────────────────────────────────────
# Dollar neutrality
# ─────────────────────────────────────────────────────────────────────────────

def test_dollar_neutral():
    """Long and short exposure should be equal (within floating point)."""
    alpha = make_alpha()
    # Half the stocks overbought, half oversold
    overrides = {i: (0.25 if i < 5 else -0.25) for i in range(UNIVERSE)}
    data = make_data(overrides)
    weights = alpha.generate_day(0, data, {})
    long_total = weights[weights > 0].sum()
    short_total = abs(weights[weights < 0].sum())
    assert abs(long_total - short_total) < 1e-9, (
        f"Portfolio not dollar neutral: long={long_total:.4f}, short={short_total:.4f}"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Sector with too few peers is skipped
# ─────────────────────────────────────────────────────────────────────────────

def test_small_sector_skipped():
    """Sectors with fewer than MIN_SECTOR_SIZE stocks produce no signal."""
    alpha = make_alpha()
    lookback = 15
    close = np.tile(np.arange(100, 100 + lookback, dtype=float), (UNIVERSE, 1)).T
    close[-1, 0] = close[-11, 0] * 1.5   # big move but sector too small

    # Put stock 0 alone in its own sector, rest in "Tech"
    sector = np.full((lookback, UNIVERSE), "Tech", dtype=object)
    sector[:, 0] = "Lonely"

    data = {"close": close, "sector": sector}
    weights = alpha.generate_day(0, data, {})
    assert weights[0] == 0, "Stock in an undersized sector should not get a signal"
