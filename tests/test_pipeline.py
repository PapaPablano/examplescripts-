"""Tests for the option analysis pipeline orchestration."""

from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd

from option_analysis.cache import InMemoryCacheBackend
from option_analysis.config import AppConfig
from option_analysis.data_collection import TimeframeCollector
from option_analysis.data_fetching import HistoricalDataFetcher
from option_analysis.data_leakage_prevention import DataLeakagePrevention, LeakageReport
from option_analysis.data_providers import StaticDataProvider
from option_analysis.feature_engineering import FeatureEngineer
from option_analysis.forecasting import ARIMAGARCHConfig, ARIMAGARCHOptimizer
from option_analysis.pipeline import OptionPipeline


class DummyTrainer:
    def __init__(self, target_col: str):
        self.target_col = target_col
        self.weight_col = None
        self._last_features: pd.DataFrame | None = None

    def train(self, frame: pd.DataFrame):
        self._last_features = frame

        class _Model:
            def __init__(self, size: int):
                self._size = size

            def predict(self, features: pd.DataFrame) -> np.ndarray:  # pragma: no cover - simple stub
                return np.zeros(len(features), dtype=float)

        return _Model(len(frame))


def test_option_pipeline_runs_end_to_end(tmp_path):
    timestamps = pd.date_range("2024-01-01", periods=2000, freq="30min")
    frame = pd.DataFrame(
        {
            "timestamp": timestamps,
            "open": np.linspace(100.0, 120.0, len(timestamps)),
            "high": np.linspace(101.0, 121.0, len(timestamps)),
            "low": np.linspace(99.0, 119.0, len(timestamps)),
            "close": np.linspace(100.5, 120.5, len(timestamps)),
            "volume": np.linspace(1000, 2000, len(timestamps)),
            "target": np.linspace(0.2, 0.8, len(timestamps)),
        }
    )

    provider = StaticDataProvider(frame=frame)
    fetcher = HistoricalDataFetcher(
        provider=provider,
        cache=InMemoryCacheBackend(),
        min_rows=100,
        min_span_days=10,
    )

    collector = TimeframeCollector(
        datetime_col="timestamp",
        close_col="close",
        timeframes={"10d": pd.Timedelta(days=10)},
        frequencies={"30m": "30min", "1h": "1h"},
    )

    leakage = DataLeakagePrevention(timestamp_col="timestamp", target_col="target")
    engineer = FeatureEngineer(steps=[])
    trainer = DummyTrainer(target_col="target")

    pipeline = OptionPipeline(
        config=AppConfig(
            data_dir=tmp_path / "data",
            feature_cache_dir=tmp_path / "cache",
            model_dir=tmp_path / "models",
        ),
        fetcher=fetcher,
        collector=collector,
        leakage=leakage,
        engineer=engineer,
        trainer=trainer,
    )

    start = datetime(2024, 1, 1)
    end = datetime(2024, 2, 15)
    result = pipeline.run("SPY", start=start, end=end, interval="30min")

    assert set(result.keys()) >= {"metrics", "leakage_report", "predictions", "forecast"}
    assert isinstance(result["leakage_report"], LeakageReport)
    assert not result["predictions"].empty
    assert {"timestamp", "target", "prediction"}.issubset(result["predictions"].columns)
    assert "mae" in result["metrics"]
    assert result["forecast"] is None
    assert result.get("forecast_report") is None


def test_option_pipeline_outputs_forecast_when_enabled(tmp_path):
    timestamps = pd.date_range("2023-01-01", periods=600, freq="1d")
    prices = np.linspace(100.0, 120.0, len(timestamps)) + np.random.default_rng(0).normal(scale=0.5, size=len(timestamps))
    frame = pd.DataFrame(
        {
            "timestamp": timestamps,
            "open": prices + np.random.default_rng(1).normal(scale=0.2, size=len(timestamps)),
            "high": prices + np.abs(np.random.default_rng(2).normal(scale=0.4, size=len(timestamps))),
            "low": prices - np.abs(np.random.default_rng(3).normal(scale=0.4, size=len(timestamps))),
            "close": prices,
            "volume": np.linspace(10_000, 20_000, len(timestamps)),
            "target": np.roll(prices, -1),
        }
    )

    provider = StaticDataProvider(frame=frame)
    fetcher = HistoricalDataFetcher(
        provider=provider,
        cache=InMemoryCacheBackend(),
        min_rows=100,
        min_span_days=30,
    )

    pipeline = OptionPipeline(
        config=AppConfig(
            data_dir=tmp_path / "data",
            feature_cache_dir=tmp_path / "cache",
            model_dir=tmp_path / "models",
        ),
        fetcher=fetcher,
        collector=TimeframeCollector(),
        leakage=DataLeakagePrevention(timestamp_col="timestamp", target_col="target"),
        engineer=FeatureEngineer(steps=[]),
        trainer=DummyTrainer(target_col="target"),
        forecaster=ARIMAGARCHOptimizer(
            significance=0.1,
            lb_lags=5,
            max_total_order=6,
            evaluate_walk_forward=False,
            config_candidates=[
                ARIMAGARCHConfig((1, 1, 1), (1, 1)),
                ARIMAGARCHConfig((1, 1, 0), (1, 1)),
                ARIMAGARCHConfig((0, 1, 1), (1, 1)),
            ],
        ),
        forecast_horizon=5,
        minimum_forecast_points=200,
    )

    result = pipeline.run("SPY", start=timestamps[0], end=timestamps[-1], interval="1d")

    forecast = result["forecast"]
    assert forecast is not None
    assert len(forecast) == 5
    assert {"timestamp", "mean", "volatility"}.issubset(forecast.columns)
    assert (forecast["volatility"] >= 0).all()
    report = result.get("forecast_report")
    assert report is not None
    assert report.best_result.config.arima_order[1] >= 0


def test_pipeline_derives_target_when_missing(tmp_path):
    timestamps = pd.date_range("2024-01-01", periods=800, freq="1d")
    close = np.linspace(50.0, 75.0, len(timestamps))
    frame = pd.DataFrame(
        {
            "timestamp": timestamps,
            "open": close + 0.5,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": np.linspace(5_000, 10_000, len(timestamps)),
        }
    )

    provider = StaticDataProvider(frame=frame)
    fetcher = HistoricalDataFetcher(
        provider=provider,
        cache=InMemoryCacheBackend(),
        min_rows=100,
        min_span_days=30,
    )

    pipeline = OptionPipeline(
        config=AppConfig(
            data_dir=tmp_path / "data",
            feature_cache_dir=tmp_path / "cache",
            model_dir=tmp_path / "models",
        ),
        fetcher=fetcher,
        collector=TimeframeCollector(),
        leakage=DataLeakagePrevention(timestamp_col="timestamp", target_col="target"),
        engineer=FeatureEngineer(steps=[]),
        trainer=DummyTrainer(target_col="target"),
    )

    result = pipeline.run("ETF", start=timestamps[0], end=timestamps[-1], interval="1d")
    predictions = result["predictions"]

    assert "target" in predictions.columns
    assert not predictions.empty


def test_pipeline_skips_sparse_features() -> None:
    timestamps = pd.date_range("2024-01-01", periods=10, freq="1d")
    frame = pd.DataFrame(
        {
            "timestamp": timestamps,
            "target": np.arange(len(timestamps), dtype=float),
            "dense_feature": np.linspace(0.0, 1.0, len(timestamps)),
            "sparse_feature": [np.nan] * 8 + [0.1, 0.2],
        }
    )

    pipeline = OptionPipeline(
        config=AppConfig(),
        fetcher=StaticDataProvider(frame=frame),
        collector=TimeframeCollector(),
        leakage=DataLeakagePrevention(timestamp_col="timestamp", target_col="target"),
        engineer=FeatureEngineer(steps=[]),
        trainer=DummyTrainer(target_col="target"),
    )

    features = pipeline._select_feature_columns(frame)
    assert "dense_feature" in features
    assert "sparse_feature" not in features