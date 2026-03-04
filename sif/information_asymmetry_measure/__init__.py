"""
Information Asymmetry Measure (IAM) — SVB Case Study
=====================================================
Comprehensive single-stock information asymmetry analysis applied to
Silicon Valley Bank's collapse (March 2023).

Modules
-------
components : IAM feature engineering (Amihud, Kyle Lambda, spreads, etc.)
pipeline   : End-to-end data pipeline and regime detection
events     : Event study framework around SVB collapse
plots      : Publication-quality visualizations
backtests  : Signal evaluation and predictive analytics
config     : Project configuration
"""

from .data import load_equity_panel

__all__ = ["load_equity_panel"]
