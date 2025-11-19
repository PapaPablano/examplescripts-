"""Launch the option analysis pipeline with a synthetic data provider."""

from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from pandas.tseries.frequencies import to_offset

from option_analysis.cache import InMemoryCacheBackend
from option_analysis.config import AppConfig
from option_analysis.data_collection import TimeframeCollector
from option_analysis.data_fetching import HistoricalDataFetcher
from option_analysis.data_leakage_prevention import DataLeakagePrevention
from option_analysis.data_providers import AlphaVantageProvider, StaticDataProvider
from option_analysis.feature_engineering import FeatureEngineer
from option_analysis.forecasting import ARIMAGARCHForecaster
from option_analysis.modeling import ModelTrainer
from option_analysis.pipeline import OptionPipeline
from option_analysis.visualization import plot_comprehensive_results


@dataclass(slots=True)
class BaselineTrainer:
    """Very simple trainer used for the launch script to avoid heavyweight deps."""

    target_col: str
    weight_col: str | None = None

    def train(self, frame: pd.DataFrame):
        target_mean = float(frame[self.target_col].mean())

        class _Model:
            def __init__(self, fill_value: float):
                self._fill_value = fill_value

            def predict(self, features: pd.DataFrame) -> np.ndarray:
                return np.full(len(features), self._fill_value, dtype=float)

        return _Model(target_mean)


REQUIRED_COLUMNS = {"timestamp", "open", "high", "low", "close"}


def ensure_daily_for_garch(frame: pd.DataFrame, *, forecast_enabled: bool, source: str) -> pd.DataFrame:
    """Resample intraday data to daily cadence when forecasting is enabled."""

    if not forecast_enabled or frame.empty:
        return frame

    if source == "synthetic":
        return frame

    timestamps = pd.to_datetime(frame["timestamp"], errors="coerce")
    inferred_freq = pd.infer_freq(timestamps.sort_values())
    if inferred_freq is not None:
        try:
            if pd.to_timedelta(inferred_freq) >= pd.Timedelta(days=1):
                return frame
        except ValueError:
            pass

    indexed = frame.copy()
    indexed["timestamp"] = timestamps
    indexed = indexed.dropna(subset=["timestamp"]).sort_values("timestamp")
    indexed = indexed.set_index("timestamp")

    aggregations: dict[str, str] = {}
    if "open" in indexed:
        aggregations["open"] = "first"
    if "high" in indexed:
        aggregations["high"] = "max"
    if "low" in indexed:
        aggregations["low"] = "min"
    if "close" in indexed:
        aggregations["close"] = "last"
    if "volume" in indexed:
        aggregations["volume"] = "sum"

    if not aggregations:
        return frame

    daily = (
        indexed.resample("1D", label="right", closed="right").agg(aggregations).dropna(subset=["close"])
    )

    if daily.empty:
        return frame

    daily = daily.reset_index()
    daily["target"] = daily["close"].shift(-1).ffill()
    print("Resampled input data to daily frequency for GARCH stability.")  # noqa: T201 user feedback
    return daily


def _fetch_alpha_vantage_frame(symbol: str, lookback_days: int, interval: str) -> pd.DataFrame:
    provider = AlphaVantageProvider()
    end = datetime.utcnow()
    start = end - timedelta(days=lookback_days)
    frame = provider.fetch(symbol=symbol, start=start, end=end, interval=interval)
    frame["target"] = frame["close"].shift(-1).ffill()
    return frame


def _make_synthetic_frame(periods: int = 3000) -> pd.DataFrame:
    end = datetime.now().replace(minute=0, second=0, microsecond=0)
    index = pd.date_range(end - timedelta(minutes=30 * (periods - 1)), periods=periods, freq="30min")
    base = np.linspace(100.0, 120.0, periods)
    noise = np.random.normal(scale=0.5, size=periods)
    close = base + noise
    frame = pd.DataFrame(
        {
            "timestamp": index,
            "open": close + np.random.normal(scale=0.2, size=periods),
            "high": close + np.abs(np.random.normal(scale=0.4, size=periods)),
            "low": close - np.abs(np.random.normal(scale=0.4, size=periods)),
            "close": close,
            "volume": np.linspace(1_000, 3_000, periods) + np.random.normal(scale=50, size=periods),
        }
    )
    frame["target"] = frame["close"].shift(-1).ffill()
    return frame


def _load_csv_frame(path: str | Path) -> pd.DataFrame:
    csv_path = Path(path).expanduser().resolve()
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV path not found: {csv_path}")

    frame = pd.read_csv(csv_path)
    if frame.empty:
        raise ValueError(f"CSV file {csv_path} is empty")

    if "timestamp" not in frame.columns:
        time_column = next((col for col in ("time", "Time") if col in frame.columns), None)
        if time_column is not None:
            frame["timestamp"] = pd.to_datetime(frame[time_column], unit="s")
        else:
            raise ValueError("CSV must include a 'timestamp' column or epoch 'time' column")

    frame = frame.drop(columns=[col for col in ("time", "Time") if col in frame.columns], errors="ignore")

    frame = frame.rename(
        columns={
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
        }
    )
    missing_price_cols = REQUIRED_COLUMNS - set(frame.columns)
    if missing_price_cols:
        raise ValueError(f"CSV missing required columns: {sorted(missing_price_cols)}")

    if "volume" not in frame.columns:
        frame["volume"] = np.nan

    column_order = ["timestamp", "open", "high", "low", "close", "volume"]
    present_columns = [col for col in column_order if col in frame.columns]
    frame = frame.loc[:, present_columns].copy()
    numeric_columns = [col for col in ["open", "high", "low", "close", "volume"] if col in frame.columns]
    frame[numeric_columns] = frame[numeric_columns].apply(pd.to_numeric, errors="coerce")
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True).dt.tz_convert(None)
    frame = frame.sort_values("timestamp").drop_duplicates("timestamp")
    indexed = frame.set_index("timestamp")
    inferred = pd.infer_freq(indexed.index)
    if inferred:
        try:
            indexed.index.freq = to_offset(inferred)
        except (ValueError, TypeError):  # pragma: no cover - irregular index
            pass
    frame = indexed.reset_index()
    frame["target"] = frame["close"].shift(-1).ffill()
    frame = frame.dropna(subset=["open", "high", "low", "close"])
    return frame


def _build_trainer(mode: str) -> object:
    if mode == "xgboost":
        return ModelTrainer(
            params={
                "n_estimators": 100,
                "max_depth": 3,
                "learning_rate": 0.1,
                "subsample": 0.7,
                "colsample_bytree": 0.8,
                "n_jobs": 1,
                "verbosity": 0,
            },
            target_col="target",
        )
    return BaselineTrainer(target_col="target")


def run(
    debug: bool = False,
    trainer_mode: str = "xgboost",
    enable_forecast: bool = True,
    forecast_horizon: int = 20,
    csv_path: str | None = None,
    use_alpha_vantage: bool = False,
    symbol: str = "SYN",
    alpha_interval: str = "daily",
    alpha_lookback_days: int = 730,
    plot_output: str | None = None,
) -> None:
    if csv_path and use_alpha_vantage:
        raise ValueError("Cannot supply both csv_path and --use-alpha-vantage simultaneously")

    if use_alpha_vantage:
        frame = _fetch_alpha_vantage_frame(symbol=symbol, lookback_days=alpha_lookback_days, interval=alpha_interval)
        frame_source = "alpha"
    else:
        frame = _load_csv_frame(csv_path) if csv_path else _make_synthetic_frame()
        frame_source = "csv" if csv_path else "synthetic"
    frame = ensure_daily_for_garch(frame, forecast_enabled=enable_forecast, source=frame_source)
    min_rows_required = 500 if frame_source == "synthetic" else min(500, len(frame))

    provider = StaticDataProvider(frame=frame)
    fetcher = HistoricalDataFetcher(
        provider=provider,
        cache=InMemoryCacheBackend(),
        min_rows=min_rows_required,
        min_span_days=30,
    )

    def _make_pipeline(selected_trainer: object, selected_forecaster: ARIMAGARCHForecaster | None) -> OptionPipeline:
        return OptionPipeline(
            config=AppConfig(),
            fetcher=fetcher,
            collector=TimeframeCollector(),
            leakage=DataLeakagePrevention(timestamp_col="timestamp", target_col="target"),
            engineer=FeatureEngineer(steps=[]),
            trainer=selected_trainer,
            forecaster=selected_forecaster,
            forecast_horizon=forecast_horizon,
        )

    trainer = _build_trainer(trainer_mode)
    forecaster = None
    if enable_forecast:
        forecaster = ARIMAGARCHForecaster(
            arima_order=(1, 1, 1),
            garch_order=(1, 0, 1),
            volatility="EGARCH",
            distribution="studentst",
        )

    pipeline = _make_pipeline(trainer, forecaster)

    start = frame["timestamp"].iloc[0].to_pydatetime()
    end = frame["timestamp"].iloc[-1].to_pydatetime()
    pipeline_interval = "30min" if frame_source == "synthetic" else "1d"
    try:
        result = pipeline.run(symbol=symbol, start=start, end=end, interval=pipeline_interval)
    except RuntimeError as exc:
        if trainer_mode == "xgboost" and "xgboost" in str(exc).lower():
            print("XGBoost unavailable or misconfigured; falling back to baseline trainer.")  # noqa: T201
            trainer = _build_trainer("baseline")
            pipeline = _make_pipeline(trainer, None)
            result = pipeline.run(symbol=symbol, start=start, end=end, interval=pipeline_interval)
        else:
            raise

    print("Pipeline metrics:", result["metrics"])  # noqa: T201 default CLI output
    if debug:
        print("Leakage report:", result["leakage_report"])  # noqa: T201 debug aid
        print(result["predictions"].head())  # noqa: T201 preview
    forecast = result.get("forecast")
    if forecast is not None:
        print("Forecast preview:")  # noqa: T201 user info
        print(forecast.head())  # noqa: T201 concise view

    if plot_output:
        forecast_frame = forecast if isinstance(forecast, pd.DataFrame) else pd.DataFrame()
        figure = plot_comprehensive_results(result["predictions"], forecast_frame, result["metrics"])
        output_path = Path(plot_output).expanduser().resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        figure.write_html(str(output_path))
        print(f"Saved interactive dashboard to {output_path}")  # noqa: T201 user info


def main() -> None:
    parser = ArgumentParser(description="Launch the option analysis pipeline with synthetic data.")
    parser.add_argument("--debug", action="store_true", help="Enable verbose diagnostics output.")
    parser.add_argument(
        "--trainer",
        choices=["baseline", "xgboost"],
        default="xgboost",
        help="Select the trainer implementation to use.",
    )
    parser.add_argument("--no-forecast", action="store_true", help="Disable ARIMA-GARCH forecasting output.")
    parser.add_argument(
        "--forecast-horizon",
        type=int,
        default=20,
        help="Number of future steps to forecast when forecasting is enabled.",
    )
    parser.add_argument(
        "--csv-path",
        type=str,
        help="Optional CSV file providing price history; overrides synthetic data when supplied.",
    )
    parser.add_argument("--use-alpha-vantage", action="store_true", help="Fetch live data from Alpha Vantage.")
    parser.add_argument(
        "--symbol",
        type=str,
        default="SYN",
        help="Ticker symbol to analyze; required when fetching from Alpha Vantage.",
    )
    parser.add_argument(
        "--alpha-interval",
        choices=["daily", "1d", "60min", "30min"],
        default="daily",
        help="Interval requested from Alpha Vantage when live data is enabled.",
    )
    parser.add_argument(
        "--alpha-lookback-days",
        type=int,
        default=730,
        help="Number of calendar days to request from Alpha Vantage when live data is enabled.",
    )
    parser.add_argument(
        "--plot-output",
        type=str,
        help="Optional HTML path for saving an interactive dashboard.",
    )
    args = parser.parse_args()
    run(
        debug=args.debug,
        trainer_mode=args.trainer,
        enable_forecast=not args.no_forecast,
        forecast_horizon=args.forecast_horizon,
        csv_path=args.csv_path,
        use_alpha_vantage=args.use_alpha_vantage,
        symbol=args.symbol,
        alpha_interval=args.alpha_interval,
        alpha_lookback_days=args.alpha_lookback_days,
        plot_output=args.plot_output,
    )


if __name__ == "__main__":
    main()
