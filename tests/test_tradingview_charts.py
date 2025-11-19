"""
Test TradingView Lightweight Charts integration.
"""

from __future__ import annotations

import pytest

from tests.utils import load_data
from main_production_system.dashboard.charts.lightweight_chart_builder import (
    LightweightChartBuilder,
)
from main_production_system.dashboard.charts.indicator_overlays import (
    KDJOverlay,
    SuperTrendOverlay,
)
from main_production_system.dashboard.charts.chart_utils import prepare_chart_data


def test_chart_builder_initialization():
    """Test chart builder creates valid chart object."""
    builder = LightweightChartBuilder()
    chart = builder.get_chart()
    assert chart is not None


def test_supertrend_overlay():
    """Test SuperTrend overlay renders without errors."""
    df = load_data("SPY", "1h", days=30)
    df_chart = prepare_chart_data("SPY", "1h", df)

    builder = LightweightChartBuilder()
    chart = builder.set_ohlcv_data(df_chart).get_chart()

    chart = SuperTrendOverlay.add_to_chart(chart, df_chart)
    assert chart is not None


def test_kdj_subchart():
    """Test KDJ subchart creation."""
    df = load_data("SPY", "1h", days=30)
    df_chart = prepare_chart_data("SPY", "1h", df)

    builder = LightweightChartBuilder()
    chart = builder.set_ohlcv_data(df_chart).get_chart()

    kdj_chart = KDJOverlay.create_subchart(chart, df_chart)
    assert kdj_chart is not None


