"""
Test unified sidebar controls and data pipeline integration.
"""

from __future__ import annotations

import pytest

from main_production_system.dashboard.sidebar_controls import DashboardControls
from main_production_system.dashboard.data_pipeline import DataPipeline


def test_sidebar_controls_defaults(monkeypatch):
    """Verify sidebar control defaults via session state getters."""
    # No Streamlit rendering in tests; rely on session defaults
    symbol, timeframe, days = DashboardControls.get_controls()
    assert symbol in DashboardControls.SUPPORTED_SYMBOLS
    assert timeframe in DashboardControls.SUPPORTED_TIMEFRAMES
    assert 7 <= days <= 90


def test_full_pipeline():
    """Test end-to-end: load → features → waves."""
    result = DataPipeline.full_pipeline("SPY", "1h", 30)
    assert result["status"] == "success"
    assert result["ohlcv"] is not None
    assert result["features"] is not None
    assert result["waves"] is not None
    assert isinstance(result["waves"], list)


def test_data_cache():
    """Verify caching returns the same data across repeated calls."""
    df1 = DataPipeline.load_ohlcv("SPY", "1h", 30)
    df2 = DataPipeline.load_ohlcv("SPY", "1h", 30)
    assert df1 is not None and df2 is not None
    assert df1.equals(df2)
