"""Tests for forecasting utilities and data providers."""

from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from option_analysis.data_providers import AlphaVantageProvider
from option_analysis.forecasting import (
    ARIMAGARCHConfig,
    ARIMAGARCHForecaster,
    ARIMAGARCHGridSearch,
    ARIMAGARCHOptimizer,
    StationarityReport,
    WalkForwardValidator,
    compute_log_returns,
    prioritized_configurations,
    run_stationarity_tests,
)


pytest.importorskip("arch")
pytest.importorskip("statsmodels")


class _DummyResponse:
    def __init__(self, payload: dict):
        self._payload = payload

    def raise_for_status(self) -> None:  # pragma: no cover - trivial
        return None

    def json(self) -> dict:
        return self._payload


class _DummySession:
    def __init__(self, payload: dict):
        self._payload = payload

    def get(self, url: str, params: dict, timeout: int):  # pragma: no cover - simple stub
        return _DummyResponse(self._payload)


def _sample_payload() -> dict:
    return {
        "Meta Data": {},
        "Time Series (Daily)": {
            "2024-01-02": {
                "1. open": "100.0",
                "2. high": "101.0",
                "3. low": "99.5",
                "4. close": "100.5",
                "6. volume": "123456",
            }
        },
    }


def test_alpha_vantage_provider_parses_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = AlphaVantageProvider(api_key="test", session=_DummySession(_sample_payload()))
    start = datetime(2024, 1, 1)
    end = datetime(2024, 1, 3)
    frame = provider.fetch("SPY", start=start, end=end, interval="1d")

    assert len(frame) == 1
    assert frame.iloc[0]["close"] == pytest.approx(100.5)
    assert frame.columns.tolist() == ["timestamp", "open", "high", "low", "close", "volume"]


def test_alpha_vantage_provider_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ALPHA_VANTAGE_API_KEY", raising=False)
    with pytest.raises(ValueError):
        AlphaVantageProvider()


def test_arima_garch_forecaster_produces_forecast() -> None:
    rng = np.random.default_rng(42)
    prices = 100 + np.cumsum(rng.normal(scale=0.5, size=600))
    index = pd.date_range("2010-01-01", periods=len(prices), freq="D")
    series = pd.Series(prices, index=index, name="close")

    forecaster = ARIMAGARCHForecaster(arima_order=(1, 0, 1), garch_order=(1, 1))
    result = forecaster.fit(series)

    forecast = result.forecast(5)
    assert set(forecast.keys()) == {"mean", "volatility"}
    assert forecast["mean"].shape == (5,)
    assert forecast["volatility"].shape == (5,)
    assert np.all(forecast["volatility"] >= 0)
    assert result.garch_order == (1, 1)
    assert result.volatility_model == "GARCH"
    assert np.isfinite(result.information_criteria.get("aic", np.nan))

    with pytest.raises(ValueError):
        result.forecast(0)

    fresh_forecaster = ARIMAGARCHForecaster()
    with pytest.raises(RuntimeError):
        fresh_forecaster.forecast(1)

    forecaster_three = ARIMAGARCHForecaster(arima_order=(1, 0, 1), garch_order=(1, 0, 1))
    result_three = forecaster_three.fit(series)
    assert result_three.garch_order == (1, 0, 1)

    forecaster_egarch = ARIMAGARCHForecaster(
        arima_order=(1, 0, 1),
        garch_order=(1, 0, 1),
        volatility="EGARCH",
    )
    result_egarch = forecaster_egarch.fit(series)
    assert result_egarch.volatility_model == "EGARCH"
    assert np.isfinite(result_egarch.information_criteria.get("loglikelihood", np.nan))

    forecaster_bad = ARIMAGARCHForecaster(arima_order=(1, 0, 1), garch_order=(1, 1, 1, 1))
    with pytest.raises(ValueError):
        forecaster_bad.fit(series)


def test_prioritized_configurations_expose_variants() -> None:
    configs = prioritized_configurations(d=1)
    volatilities = {cfg.volatility for cfg in configs}
    distributions = {cfg.distribution for cfg in configs}
    orders = {len(cfg.garch_order) for cfg in configs}

    assert "EGARCH" in volatilities
    assert "studentst" in distributions
    assert 3 in orders


def test_stationarity_workflow_reports_stationary_returns() -> None:
    rng = np.random.default_rng(42)
    returns = rng.normal(loc=0.0002, scale=0.015, size=350)
    prices = 100 * np.exp(np.cumsum(returns))
    index = pd.date_range("2023-01-01", periods=len(prices), freq="D")
    price_series = pd.Series(prices, index=index)

    log_returns = compute_log_returns(price_series)

    _, report = run_stationarity_tests(log_returns, significance=0.05, max_difference=0)

    assert report.stationary
    assert report.difference_order == 0


def test_stationarity_report_handles_kpss_disagreement() -> None:
    report = StationarityReport(
        adf_pvalue=0.01,
        adf_stationary=True,
        kpss_pvalue=0.001,
        kpss_stationary=False,
        pp_pvalue=0.02,
        pp_stationary=True,
        difference_order=0,
    )

    assert report.stationary

    conflicting = StationarityReport(
        adf_pvalue=0.08,
        adf_stationary=False,
        kpss_pvalue=0.2,
        kpss_stationary=True,
        pp_pvalue=0.12,
        pp_stationary=False,
        difference_order=0,
    )

    assert not conflicting.stationary


def test_grid_search_ranks_configurations() -> None:
    rng = np.random.default_rng(0)
    steps = rng.normal(scale=0.3, size=240)
    prices = pd.Series(100 + np.cumsum(steps), index=pd.date_range("2019-01-01", periods=240, freq="D"))

    configs = prioritized_configurations(d=1)
    grid = ARIMAGARCHGridSearch(configs, significance=0.1, lb_lags=5, max_total_order=6)
    results = grid.evaluate(prices)

    assert results
    best = results[0]
    assert isinstance(best.config, ARIMAGARCHConfig)
    assert np.isfinite(best.aic)


def test_walk_forward_validator_returns_metrics() -> None:
    rng = np.random.default_rng(7)
    prices = pd.Series(50 + np.cumsum(rng.normal(scale=0.2, size=140)), index=pd.date_range("2021-01-01", periods=140, freq="D"))

    validator = WalkForwardValidator(initial_window=80, horizon=1, window_type="rolling", step_size=10)
    metrics = validator.evaluate(prices, ARIMAGARCHConfig((1, 1, 1), (1, 1)))

    assert not metrics.predictions.empty
    assert np.isfinite(metrics.rmse)
    assert np.isfinite(metrics.mae)


def test_arima_garch_optimizer_selects_model() -> None:
    rng = np.random.default_rng(3)
    prices = pd.Series(100 + np.cumsum(rng.normal(scale=0.4, size=260)), index=pd.date_range("2018-01-01", periods=260, freq="D"))

    optimizer = ARIMAGARCHOptimizer(
        significance=0.1,
        lb_lags=5,
        max_total_order=6,
        evaluate_walk_forward=False,
        config_candidates=prioritized_configurations(d=1)[:3],
    )

    result = optimizer.fit(prices)
    forecast = optimizer.forecast(3)

    assert set(forecast.keys()) == {"mean", "volatility"}
    assert optimizer.report is not None
    assert np.all(forecast["volatility"] >= 0)