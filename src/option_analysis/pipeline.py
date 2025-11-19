"""Orchestration pipeline for the stock analysis platform."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, Optional

import numpy as np
import pandas as pd
from pandas.tseries.frequencies import to_offset

from .config import AppConfig
from .data_collection import TimeframeCollector
from .data_fetching import HistoricalDataFetcher
from .data_leakage_prevention import DataLeakagePrevention, LeakageReport, TimeSplitResult
from .forecasting import ARIMAGARCHForecaster
from .feature_engineering import FeatureEngineer
from .modeling import ModelTrainer


class PipelineConfigurationError(RuntimeError):
    """Raised when the pipeline is misconfigured with incompatible components."""


@dataclass(slots=True)
class OptionPipeline:
    """End-to-end pipeline that fetches data, engineers features, and trains models."""

    config: AppConfig
    fetcher: HistoricalDataFetcher
    collector: TimeframeCollector
    leakage: DataLeakagePrevention
    engineer: FeatureEngineer
    trainer: ModelTrainer
    forecaster: Optional[ARIMAGARCHForecaster] = None
    forecast_horizon: int = 20
    minimum_forecast_points: int = 200

    def run(
        self,
        symbol: str,
        start: datetime,
        end: datetime,
        interval: str = "1d",
    ) -> dict[str, object]:
        """Execute the pipeline and return metrics, leakage report, and predictions."""
        self.config.ensure_directories()

        base = self.fetcher.fetch(symbol, start, end, interval)
        if base.empty:
            raise ValueError("Fetched dataset is empty; aborting pipeline execution")

        collected = self.collector.collect(base)
        flattened = self._flatten_views(collected)
        merged = self._merge_resampled(base, flattened)
        if merged.empty:
            raise ValueError("Merged dataset is empty after aligning resampled views")

        feature_frame = self.leakage.create_forward_only_features(
            merged,
            price_col=self.collector.close_col,
            volume_col="volume" if "volume" in merged else None,
        )

        engineered = self.engineer.transform(feature_frame)

        if self.trainer.target_col not in engineered:
            if self.collector.close_col not in engineered:
                msg = (
                    f"Unable to derive target column '{self.trainer.target_col}' because"
                    f" '{self.collector.close_col}' is missing from engineered frame"
                )
                raise ValueError(msg)
            engineered[self.trainer.target_col] = engineered[self.collector.close_col].shift(-1)

        feature_columns = self._select_feature_columns(engineered)
        engineered = engineered.dropna(subset=feature_columns)
        if engineered.empty:
            raise ValueError("No rows remain after dropping rows with missing feature values")
        report = self.leakage.validate_no_future_leakage(engineered, feature_columns=feature_columns)

        splits = self.leakage.create_time_based_splits(engineered)
        cleaned_splits = self._clean_splits(splits, feature_columns)

        model, prediction_frame = self._train_and_predict(cleaned_splits, feature_columns)
        metrics = self._compute_metrics(prediction_frame[self.trainer.target_col], prediction_frame["prediction"])
        
        # Extract feature importance from XGBoost model if available
        feature_importance = self._extract_feature_importance(model, feature_columns)
        
        # Enhanced validation: residual diagnostics and benchmark comparison
        validation_results = self._perform_enhanced_validation(
            model, cleaned_splits, feature_columns, prediction_frame
        )
        
        forecast, forecast_report = self._generate_forecast(base, interval)

        return {
            "metrics": metrics,
            "leakage_report": report,
            "split_warnings": splits.warnings,
            "predictions": prediction_frame,
            "model": model,
            "feature_importance": feature_importance,
            "forecast": forecast,
            "forecast_report": forecast_report,
            "validation_results": validation_results,
        }

    def _flatten_views(self, views: dict[str, dict[str, pd.DataFrame]]) -> pd.DataFrame:
        frames = []
        for timeframe, freq_map in views.items():
            for freq, df in freq_map.items():
                if df.empty:
                    continue
                enriched = df.copy()
                enriched["timeframe"] = timeframe
                enriched["frequency"] = freq
                frames.append(enriched)
        if not frames:
            return pd.DataFrame()
        merged = pd.concat(frames, axis=0, ignore_index=True)
        pivot = merged.pivot_table(
            index=[self.collector.datetime_col],
            columns=["timeframe", "frequency"],
            values=self.collector.close_col,
        )
        pivot.columns = [f"close_{timeframe}_{frequency}" for timeframe, frequency in pivot.columns]
        pivot = pivot.sort_index().reset_index()
        return pivot

    def _merge_resampled(self, base: pd.DataFrame, resampled: pd.DataFrame) -> pd.DataFrame:
        if self.collector.datetime_col not in base:
            msg = f"Dataset missing '{self.collector.datetime_col}' column"
            raise KeyError(msg)

        base_frame = base.copy()
        base_frame[self.collector.datetime_col] = pd.to_datetime(
            base_frame[self.collector.datetime_col], errors="coerce"
        )
        base_frame = base_frame.dropna(subset=[self.collector.datetime_col])
        base_frame = base_frame.sort_values(self.collector.datetime_col)

        resampled_frame = resampled.copy()
        resampled_frame[self.collector.datetime_col] = pd.to_datetime(
            resampled_frame[self.collector.datetime_col], errors="coerce"
        )
        resampled_frame = resampled_frame.dropna(subset=[self.collector.datetime_col])
        resampled_frame = resampled_frame.sort_values(self.collector.datetime_col)

        if resampled_frame.empty:
            return base_frame

        merged = pd.merge_asof(
            base_frame,
            resampled_frame,
            on=self.collector.datetime_col,
            direction="backward",
            tolerance=self._max_frequency_timedelta(),
        )
        return merged

    def _max_frequency_timedelta(self) -> pd.Timedelta:
        deltas = [pd.to_timedelta(freq) for freq in self.collector.frequencies.values()]
        if not deltas:
            return pd.Timedelta(0)
        return max(deltas)

    def _select_feature_columns(self, frame: pd.DataFrame) -> list[str]:
        excluded = {self.leakage.timestamp_col, self.trainer.target_col, self.trainer.weight_col}
        features: list[str] = []
        for col in frame.columns:
            if col in excluded:
                continue
            series = frame[col]
            if not series.notna().any():
                continue
            valid_ratio = float(series.notna().mean())
            if valid_ratio < 0.3:
                continue
            features.append(col)
        return features

    def _clean_splits(
        self,
        splits: TimeSplitResult,
        feature_columns: Iterable[str],
    ) -> TimeSplitResult:
        def _prepare(df: pd.DataFrame) -> pd.DataFrame:
            subset = df[[self.leakage.timestamp_col, self.trainer.target_col, *feature_columns]].copy()
            subset = subset.dropna(subset=[self.trainer.target_col])
            subset = subset.dropna(axis=0)
            return subset

        return TimeSplitResult(
            train=_prepare(splits.train),
            validation=_prepare(splits.validation),
            test=_prepare(splits.test),
            warnings=splits.warnings,
        )

    def _train_and_predict(
        self,
        splits: TimeSplitResult,
        feature_columns: Iterable[str],
    ) -> tuple[object, pd.DataFrame]:
        self._validate_trainer_interface()
        train = splits.train
        if train.empty:
            raise ValueError("Training split is empty after cleaning")

        drop_columns = [self.trainer.target_col, self.leakage.timestamp_col]
        if self.trainer.weight_col and self.trainer.weight_col in train:
            drop_columns.append(self.trainer.weight_col)

        train_frame = train.drop(columns=[self.leakage.timestamp_col], errors="ignore")
        model = self.trainer.train(train_frame)

        test = splits.test
        if test.empty:
            raise ValueError("Test split is empty after cleaning")

        prediction_features = test.drop(columns=drop_columns, errors="ignore")
        predictions = model.predict(prediction_features)
        result = test[[self.leakage.timestamp_col, self.trainer.target_col]].copy()
        result["prediction"] = predictions
        return model, result
    
    def _perform_enhanced_validation(self, 
                                   model, 
                                   splits: TimeSplitResult, 
                                   feature_columns: Iterable[str],
                                   prediction_frame: pd.DataFrame) -> Dict[str, Any]:
        """Perform enhanced validation including residual diagnostics and benchmark comparison."""
        validation_results = {}
        
        try:
            # Prepare data for validation
            train = splits.train
            test = splits.test
            
            # Extract features and targets
            train_features = train.drop(columns=[self.leakage.timestamp_col, self.trainer.target_col], errors="ignore")
            train_target = train[self.trainer.target_col]
            test_features = test.drop(columns=[self.leakage.timestamp_col, self.trainer.target_col], errors="ignore")
            test_target = test[self.trainer.target_col]
            
            # Ensure we have the right feature columns
            available_features = [col for col in feature_columns if col in train_features.columns]
            if not available_features:
                return {"error": "No matching features found for validation"}
            
            train_features = train_features[available_features]
            test_features = test_features[available_features]
            
            # 1. Residual Diagnostics (if model supports it)
            if hasattr(model, 'analyze_residuals'):
                try:
                    residual_analysis = model.analyze_residuals(test_features, test_target)
                    validation_results['residual_diagnostics'] = residual_analysis
                except Exception as e:
                    validation_results['residual_diagnostics'] = {'error': str(e)}
            
            # 2. Benchmark Comparison (if model supports it)
            if hasattr(model, 'compare_with_benchmarks'):
                try:
                    benchmark_comparison = model.compare_with_benchmarks(
                        train_features, train_target, test_features, test_target
                    )
                    validation_results['benchmark_comparison'] = benchmark_comparison
                except Exception as e:
                    validation_results['benchmark_comparison'] = {'error': str(e)}
            
            # 3. Model Stability Check
            stability_metrics = self._check_model_stability(model, train_features, train_target, test_features, test_target)
            validation_results['stability_metrics'] = stability_metrics
            
        except Exception as e:
            validation_results['error'] = f"Enhanced validation failed: {str(e)}"
        
        return validation_results
    
    def _check_model_stability(self, model, X_train, y_train, X_test, y_test) -> Dict[str, Any]:
        """Check model stability across train/test splits."""
        try:
            # Get predictions
            train_pred = model.predict(X_train)
            test_pred = model.predict(X_test)
            
            # Calculate metrics for both sets
            train_mae = np.mean(np.abs(y_train - train_pred))
            test_mae = np.mean(np.abs(y_test - test_pred))
            
            # Calculate stability metrics
            mae_ratio = test_mae / train_mae if train_mae > 0 else float('inf')
            performance_degradation = (test_mae - train_mae) / train_mae * 100 if train_mae > 0 else 0
            
            # Check for overfitting
            is_overfitted = mae_ratio > 1.5  # Test MAE > 50% worse than train MAE
            is_stable = mae_ratio < 2.0 and performance_degradation < 100
            
            return {
                'train_mae': train_mae,
                'test_mae': test_mae,
                'mae_ratio': mae_ratio,
                'performance_degradation_pct': performance_degradation,
                'is_overfitted': is_overfitted,
                'is_stable': is_stable,
                'stability_score': max(0, 1 - (mae_ratio - 1)) if mae_ratio > 1 else 1.0
            }
        except Exception as e:
            return {'error': str(e)}

    def _generate_forecast(self, base: pd.DataFrame, interval: str) -> tuple[Optional[pd.DataFrame], Optional[object]]:
        if not self.forecaster:
            return None, None
        if self.forecast_horizon <= 0:
            return None, getattr(self.forecaster, "report", None)

        series = base[[self.collector.datetime_col, self.collector.close_col]].copy()
        series[self.collector.datetime_col] = pd.to_datetime(series[self.collector.datetime_col], errors="coerce")
        series = series.dropna(subset=[self.collector.datetime_col, self.collector.close_col])
        series = series.sort_values(self.collector.datetime_col)

        price_series = series.set_index(self.collector.datetime_col)[self.collector.close_col]
        if isinstance(price_series.index, pd.DatetimeIndex) and price_series.index.freq is None:
            inferred = pd.infer_freq(price_series.index)
            if inferred:
                try:
                    price_series.index.freq = to_offset(inferred)
                except (ValueError, TypeError):  # pragma: no cover - inference not possible
                    pass
        if len(price_series) < self.minimum_forecast_points:
            return None, getattr(self.forecaster, "report", None)

        try:
            result = self.forecaster.fit(price_series)
            forecast = result.forecast(self.forecast_horizon)
        except Exception:  # pragma: no cover - defensive path
            return None, getattr(self.forecaster, "report", None)

        freq = self._infer_frequency(price_series.index, interval)
        future_index = pd.date_range(
            price_series.index[-1] + freq,
            periods=self.forecast_horizon,
            freq=freq,
        )

        frame = pd.DataFrame(
            {
                self.collector.datetime_col: future_index,
                "mean": forecast["mean"],
                "volatility": forecast["volatility"],
            }
        )
        return frame, getattr(self.forecaster, "report", None)

    def _infer_frequency(self, index: pd.Index, interval: str) -> pd.Timedelta:
        if isinstance(index, pd.DatetimeIndex) and len(index) >= 2:
            diffs = index.to_series().diff().dropna()
            if not diffs.empty:
                median = diffs.median()
                if pd.notna(median) and median != pd.Timedelta(0):
                    return median
        try:
            return pd.to_timedelta(interval)
        except ValueError:  # pragma: no cover - defensive fallback
            return pd.Timedelta(days=1)

    def _validate_trainer_interface(self) -> None:
        required_methods = {"train"}
        required_attrs = {"target_col"}
        missing_methods = [method for method in required_methods if not hasattr(self.trainer, method)]
        missing_attrs = [attr for attr in required_attrs if not hasattr(self.trainer, attr)]
        if missing_methods or missing_attrs:
            details = []
            if missing_methods:
                details.append(f"missing methods: {missing_methods}")
            if missing_attrs:
                details.append(f"missing attributes: {missing_attrs}")
            msg = "Trainer object is incompatible with pipeline requirements"
            if details:
                msg += f" ({'; '.join(details)})"
            raise PipelineConfigurationError(msg)

    def _compute_metrics(self, actual: pd.Series, predicted: pd.Series) -> dict[str, float]:
        errors = predicted - actual
        mae = float(np.abs(errors).mean())
        rmse = float(np.sqrt((errors**2).mean()))
        mape = float((np.abs(errors) / actual.replace(0, np.nan)).dropna().mean()) if not actual.empty else 0.0
        return {
            "mae": mae,
            "rmse": rmse,
            "mape": mape,
        }

    def _extract_feature_importance(self, model: object, feature_columns: Iterable[str]) -> Optional[pd.DataFrame]:
        """
        Extract feature importance from XGBoost model.
        
        Args:
            model: Trained model (XGBRegressor or other)
            feature_columns: List of feature column names
        
        Returns:
            DataFrame with 'feature' and 'importance' columns, or None if not available
        """
        try:
            # Check if model has feature_importances_ attribute (XGBoost, sklearn models)
            if hasattr(model, 'feature_importances_'):
                importances = model.feature_importances_
                feature_list = list(feature_columns)
                
                if len(importances) != len(feature_list):
                    return None
                
                # Create DataFrame
                importance_df = pd.DataFrame({
                    'feature': feature_list,
                    'importance': importances
                })
                
                # Sort by importance
                importance_df = importance_df.sort_values('importance', ascending=False)
                
                return importance_df
            
            return None
        except Exception:  # pragma: no cover - defensive
            return None
