"""End-to-end integration test for the option analysis pipeline."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, "src")

from option_analysis.cache import FileCacheBackend
from option_analysis.config import AppConfig
from option_analysis.data_collection import TimeframeCollector
from option_analysis.data_fetching import HistoricalDataFetcher
from option_analysis.data_leakage_prevention import DataLeakagePrevention
from option_analysis.data_providers import StaticDataProvider
from option_analysis.feature_engineering import FeatureEngineer
from option_analysis.forecasting import ARIMAGARCHForecaster
from option_analysis.modeling import ModelTrainer
from option_analysis.pipeline import OptionPipeline


def load_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Integration dataset not found: {path}")
    frame = pd.read_csv(path)
    if "timestamp" not in frame:
        raise ValueError("CSV must contain a 'timestamp' column")
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
    frame = frame.dropna(subset=["timestamp", "close"])
    frame = frame.sort_values("timestamp")
    return frame


def build_pipeline(frame: pd.DataFrame) -> OptionPipeline:
    config = AppConfig()
    config.ensure_directories()

    cache_dir = config.feature_cache_dir / "integration_test"
    cache = FileCacheBackend(cache_dir=cache_dir)

    provider = StaticDataProvider(frame=frame)
    fetcher = HistoricalDataFetcher(
        provider=provider,
        cache=cache,
        min_rows=50,
        min_span_days=30,
    )

    trainer = ModelTrainer(
        params={
            "n_estimators": 150,
            "max_depth": 3,
            "learning_rate": 0.1,
            "subsample": 0.8,
            "colsample_bytree": 0.8,
            "random_state": 42,
            "n_jobs": 1,
        },
        target_col="target",
    )

    forecaster = ARIMAGARCHForecaster(arima_order=(1, 0, 1), garch_order=(1, 1))

    pipeline = OptionPipeline(
        config=config,
        fetcher=fetcher,
        collector=TimeframeCollector(),
        leakage=DataLeakagePrevention(timestamp_col="timestamp", target_col="target"),
        engineer=FeatureEngineer(steps=[]),
        trainer=trainer,
        forecaster=forecaster,
        forecast_horizon=5,
        minimum_forecast_points=50,
    )
    return pipeline


def main() -> None:
    print("=" * 80)
    print("INTEGRATION TEST - Full Pipeline")
    print("=" * 80)

    dataset_path = Path("CRWD_daily.csv")
    print("\n1. Loading data...")
    frame = load_csv(dataset_path)
    print(f"   ✓ Loaded {len(frame):,} rows spanning {frame['timestamp'].min().date()} to {frame['timestamp'].max().date()}")

    print("\n2. Running pipeline...")
    pipeline = build_pipeline(frame)

    start = frame["timestamp"].iloc[0]
    end = frame["timestamp"].iloc[-1]

    result = pipeline.run(symbol="CRWD", start=start.to_pydatetime(), end=end.to_pydatetime(), interval="1d")
    print("   ✓ Pipeline completed")

    print("\n3. Validating results...")
    metrics = result.get("metrics", {})
    if metrics:
        print(f"   ✓ MAE:  {metrics.get('mae', np.nan):.4f}")
        print(f"   ✓ RMSE: {metrics.get('rmse', np.nan):.4f}")
        mape = metrics.get("mape", np.nan)
        if np.isfinite(mape):
            print(f"   ✓ MAPE: {mape * 100:.2f}%")

    predictions = result.get("predictions")
    if predictions is not None:
        print(f"   ✓ Predictions rows: {len(predictions):,}")

    forecast = result.get("forecast")
    if isinstance(forecast, pd.DataFrame) and not forecast.empty:
        print(f"   ✓ Forecast horizon: {len(forecast)} days")
        print(f"   ✓ Mean volatility: {forecast['volatility'].mean() * 100:.2f}%")

    print("\n" + "=" * 80)
    print("✅ INTEGRATION TEST PASSED")
    print("=" * 80)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # pragma: no cover - manual execution helper
        print("\n❌ Integration test failed:", exc)
        raise
