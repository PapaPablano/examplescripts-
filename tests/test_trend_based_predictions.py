"""Tests for trend-based prediction helpers."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pytest

from option_analysis.trend_based_predictions import (
    generate_summary_report,
    generate_trend_signal,
    method_1_basic_trend,
    plot_trend_analysis,
)


def _sample_forecast() -> pd.DataFrame:
    timestamps = pd.date_range("2025-01-01", periods=5, freq="D")
    mean_returns = np.array([0.0013, 0.0009, 0.0007, 0.0007, 0.0006])
    volatilities = np.array([0.0285, 0.0286, 0.0287, 0.0288, 0.0289])
    return pd.DataFrame({
        "timestamp": timestamps,
        "mean": mean_returns,
        "volatility": volatilities,
    })


def test_generate_trend_signal_hold() -> None:
    forecast = _sample_forecast()
    signal = generate_trend_signal(490.0, forecast)

    assert signal.signal == "HOLD"
    assert signal.forecast_days == 5
    assert pytest.approx(signal.final_price, abs=0.01) == 492.06
    assert pytest.approx(signal.pct_change, abs=0.01) == 0.42


def test_generate_summary_report_contains_expected_fields() -> None:
    forecast = _sample_forecast()
    summary = generate_summary_report(490.0, forecast, xgboost_final=492.0)

    assert summary["consensus_signal"] == "HOLD"
    assert summary["comparison_table"].shape[0] == 4
    assert "prepared_forecast" in summary
    assert pytest.approx(summary["net_change_pct"], abs=0.01) == 0.42


def test_method_1_basic_trend_price_path() -> None:
    forecast = _sample_forecast()
    price_path, signal = method_1_basic_trend(490.0, forecast)

    assert len(price_path) == 5
    assert pytest.approx(price_path["price"].iloc[-1], rel=1e-6) == signal.final_price


def test_plot_trend_analysis_returns_figure() -> None:
    forecast = _sample_forecast()
    summary = generate_summary_report(490.0, forecast)
    fig = plot_trend_analysis(490.0, forecast, summary)

    assert isinstance(fig, go.Figure)
    assert len(fig.data) > 0
