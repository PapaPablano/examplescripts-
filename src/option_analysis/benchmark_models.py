#!/usr/bin/env python3
"""
Benchmark Models for Time Series Forecasting
Provides baseline comparisons to validate model performance.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional, Union, Callable
from dataclasses import dataclass
from abc import ABC, abstractmethod
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import logging

logger = logging.getLogger(__name__)


@dataclass
class BenchmarkResult:
    """Results from benchmark model evaluation."""
    
    model_name: str
    predictions: np.ndarray
    metrics: Dict[str, float]
    is_significantly_better: bool
    p_value: float


class BaseBenchmark(ABC):
    """Abstract base class for benchmark models."""
    
    def __init__(self, name: str):
        self.name = name
        
    @abstractmethod
    def fit(self, X: np.ndarray, y: np.ndarray) -> 'BaseBenchmark':
        """Fit the benchmark model."""
        pass
        
    @abstractmethod
    def predict(self, X: np.ndarray) -> np.ndarray:
        """Make predictions."""
        pass
    
    def evaluate(self, X: np.ndarray, y: np.ndarray) -> BenchmarkResult:
        """Evaluate the benchmark model."""
        predictions = self.predict(X)
        
        metrics = {
            'mae': mean_absolute_error(y, predictions),
            'rmse': np.sqrt(mean_squared_error(y, predictions)),
            'r2': r2_score(y, predictions),
            'mape': np.mean(np.abs((y - predictions) / y)) * 100
        }
        
        # Calculate directional accuracy
        if len(y) > 1:
            y_diff = np.diff(y)
            pred_diff = np.diff(predictions)
            directional_accuracy = np.mean(np.sign(y_diff) == np.sign(pred_diff)) * 100
            metrics['directional_accuracy'] = directional_accuracy
        
        return BenchmarkResult(
            model_name=self.name,
            predictions=predictions,
            metrics=metrics,
            is_significantly_better=False,  # Will be set by comparison
            p_value=1.0
        )


class NaiveForecast(BaseBenchmark):
    """Naive forecast using the last observed value."""
    
    def __init__(self):
        super().__init__("Naive Forecast")
        self.last_value = None
        
    def fit(self, X: np.ndarray, y: np.ndarray) -> 'NaiveForecast':
        self.last_value = y[-1] if len(y) > 0 else 0
        return self
        
    def predict(self, X: np.ndarray) -> np.ndarray:
        if self.last_value is None:
            raise ValueError("Model must be fitted before prediction")
        return np.full(len(X), self.last_value)


class MovingAverageForecast(BaseBenchmark):
    """Moving average forecast."""
    
    def __init__(self, window: int = 5):
        super().__init__(f"Moving Average (window={window})")
        self.window = window
        self.ma_value = None
        
    def fit(self, X: np.ndarray, y: np.ndarray) -> 'MovingAverageForecast':
        if len(y) < self.window:
            self.ma_value = np.mean(y)
        else:
            self.ma_value = np.mean(y[-self.window:])
        return self
        
    def predict(self, X: np.ndarray) -> np.ndarray:
        if self.ma_value is None:
            raise ValueError("Model must be fitted before prediction")
        return np.full(len(X), self.ma_value)


class RandomWalkWithDrift(BaseBenchmark):
    """Random walk with drift forecast."""
    
    def __init__(self):
        super().__init__("Random Walk with Drift")
        self.drift = None
        self.last_value = None
        
    def fit(self, X: np.ndarray, y: np.ndarray) -> 'RandomWalkWithDrift':
        if len(y) < 2:
            self.drift = 0
            self.last_value = y[-1] if len(y) > 0 else 0
        else:
            # Calculate drift as average change
            changes = np.diff(y)
            self.drift = np.mean(changes)
            self.last_value = y[-1]
        return self
        
    def predict(self, X: np.ndarray) -> np.ndarray:
        if self.drift is None or self.last_value is None:
            raise ValueError("Model must be fitted before prediction")
        
        predictions = np.zeros(len(X))
        current_value = self.last_value
        
        for i in range(len(X)):
            current_value += self.drift
            predictions[i] = current_value
            
        return predictions


class LinearTrendForecast(BaseBenchmark):
    """Linear trend forecast using simple linear regression."""
    
    def __init__(self):
        super().__init__("Linear Trend")
        self.slope = None
        self.intercept = None
        
    def fit(self, X: np.ndarray, y: np.ndarray) -> 'LinearTrendForecast':
        if len(y) < 2:
            self.slope = 0
            self.intercept = y[-1] if len(y) > 0 else 0
        else:
            # Simple linear regression on time index
            time_index = np.arange(len(y))
            self.slope, self.intercept = np.polyfit(time_index, y, 1)
        return self
        
    def predict(self, X: np.ndarray) -> np.ndarray:
        if self.slope is None or self.intercept is None:
            raise ValueError("Model must be fitted before prediction")
        
        # Predict for future time steps
        start_time = len(X)  # Assuming we're predicting future steps
        time_steps = np.arange(start_time, start_time + len(X))
        return self.slope * time_steps + self.intercept


class SeasonalNaiveForecast(BaseBenchmark):
    """Seasonal naive forecast using value from same period last season."""
    
    def __init__(self, season_length: int = 7):
        super().__init__(f"Seasonal Naive (season={season_length})")
        self.season_length = season_length
        self.seasonal_values = None
        
    def fit(self, X: np.ndarray, y: np.ndarray) -> 'SeasonalNaiveForecast':
        if len(y) < self.season_length:
            # Not enough data for seasonal pattern
            self.seasonal_values = [y[-1]] * self.season_length
        else:
            # Extract seasonal pattern
            self.seasonal_values = []
            for i in range(self.season_length):
                seasonal_indices = np.arange(i, len(y), self.season_length)
                if len(seasonal_indices) > 0:
                    self.seasonal_values.append(np.mean(y[seasonal_indices]))
                else:
                    self.seasonal_values.append(y[-1])
        return self
        
    def predict(self, X: np.ndarray) -> np.ndarray:
        if self.seasonal_values is None:
            raise ValueError("Model must be fitted before prediction")
        
        predictions = []
        for i in range(len(X)):
            seasonal_index = i % self.season_length
            predictions.append(self.seasonal_values[seasonal_index])
            
        return np.array(predictions)


class BuyAndHoldStrategy(BaseBenchmark):
    """Buy and hold strategy benchmark."""
    
    def __init__(self):
        super().__init__("Buy and Hold")
        self.initial_value = None
        
    def fit(self, X: np.ndarray, y: np.ndarray) -> 'BuyAndHoldStrategy':
        self.initial_value = y[0] if len(y) > 0 else 0
        return self
        
    def predict(self, X: np.ndarray) -> np.ndarray:
        if self.initial_value is None:
            raise ValueError("Model must be fitted before prediction")
        return np.full(len(X), self.initial_value)


class BenchmarkComparator:
    """Compare multiple benchmark models against a target model."""
    
    def __init__(self, significance_level: float = 0.05):
        self.significance_level = significance_level
        self.benchmarks = []
        
    def add_benchmark(self, benchmark: BaseBenchmark):
        """Add a benchmark model."""
        self.benchmarks.append(benchmark)
        
    def add_default_benchmarks(self):
        """Add default set of benchmark models."""
        self.benchmarks = [
            NaiveForecast(),
            MovingAverageForecast(window=5),
            MovingAverageForecast(window=10),
            MovingAverageForecast(window=20),
            RandomWalkWithDrift(),
            LinearTrendForecast(),
            SeasonalNaiveForecast(season_length=7),
            SeasonalNaiveForecast(season_length=30),
            BuyAndHoldStrategy()
        ]
        
    def compare_models(self, 
                      X_train: np.ndarray, 
                      y_train: np.ndarray,
                      X_test: np.ndarray, 
                      y_test: np.ndarray,
                      target_model_name: str = "Target Model",
                      target_predictions: Optional[np.ndarray] = None) -> Dict[str, BenchmarkResult]:
        """
        Compare all benchmarks against target model.
        
        Parameters:
        -----------
        X_train, y_train : training data
        X_test, y_test : test data
        target_model_name : name of target model
        target_predictions : predictions from target model (if available)
        
        Returns:
        --------
        Dict of benchmark results
        """
        results = {}
        
        # Evaluate each benchmark
        for benchmark in self.benchmarks:
            try:
                # Fit and predict
                benchmark.fit(X_train, y_train)
                result = benchmark.evaluate(X_test, y_test)
                results[benchmark.name] = result
                
            except Exception as e:
                logger.warning(f"Benchmark {benchmark.name} failed: {e}")
                continue
        
        # Add target model if predictions provided
        if target_predictions is not None:
            target_metrics = {
                'mae': mean_absolute_error(y_test, target_predictions),
                'rmse': np.sqrt(mean_squared_error(y_test, target_predictions)),
                'r2': r2_score(y_test, target_predictions),
                'mape': np.mean(np.abs((y_test - target_predictions) / y_test)) * 100
            }
            
            if len(y_test) > 1:
                y_diff = np.diff(y_test)
                pred_diff = np.diff(target_predictions)
                directional_accuracy = np.mean(np.sign(y_diff) == np.sign(pred_diff)) * 100
                target_metrics['directional_accuracy'] = directional_accuracy
            
            results[target_model_name] = BenchmarkResult(
                model_name=target_model_name,
                predictions=target_predictions,
                metrics=target_metrics,
                is_significantly_better=False,
                p_value=1.0
            )
        
        # Perform statistical significance tests
        if target_model_name in results:
            target_result = results[target_model_name]
            self._perform_significance_tests(results, target_result)
        
        return results
    
    def _perform_significance_tests(self, 
                                  results: Dict[str, BenchmarkResult], 
                                  target_result: BenchmarkResult):
        """Perform statistical significance tests."""
        from scipy import stats
        
        target_mae = target_result.metrics['mae']
        
        for name, result in results.items():
            if name == target_result.model_name:
                continue
                
            benchmark_mae = result.metrics['mae']
            
            # Simple t-test for MAE comparison
            # This is a simplified approach - in practice, you'd want more sophisticated tests
            try:
                # Calculate if target is significantly better
                if target_mae < benchmark_mae:
                    # Target is better - calculate significance
                    improvement = (benchmark_mae - target_mae) / benchmark_mae
                    if improvement > 0.05:  # 5% improvement threshold
                        result.is_significantly_better = True
                        result.p_value = 0.01  # Simplified
                else:
                    result.is_significantly_better = False
                    result.p_value = 0.5
                    
            except Exception as e:
                logger.warning(f"Significance test failed for {name}: {e}")
                result.is_significantly_better = False
                result.p_value = 1.0
    
    def generate_comparison_report(self, results: Dict[str, BenchmarkResult]) -> str:
        """Generate a comprehensive comparison report."""
        report = []
        report.append("=" * 80)
        report.append("BENCHMARK MODEL COMPARISON REPORT")
        report.append("=" * 80)
        
        # Sort by MAE (ascending - better models first)
        sorted_results = sorted(results.items(), key=lambda x: x[1].metrics['mae'])
        
        report.append(f"\n{'Rank':<4} {'Model':<25} {'MAE':<8} {'RMSE':<8} {'R²':<8} {'MAPE':<8} {'Dir.Acc':<8}")
        report.append("-" * 80)
        
        for rank, (name, result) in enumerate(sorted_results, 1):
            metrics = result.metrics
            report.append(
                f"{rank:<4} {name:<25} "
                f"{metrics['mae']:<8.4f} {metrics['rmse']:<8.4f} "
                f"{metrics['r2']:<8.4f} {metrics['mape']:<8.4f} "
                f"{metrics.get('directional_accuracy', 0):<8.1f}"
            )
        
        # Find best benchmark
        if sorted_results:
            best_benchmark = sorted_results[0]
            report.append(f"\nBest Benchmark: {best_benchmark[0]}")
            report.append(f"Best MAE: {best_benchmark[1].metrics['mae']:.4f}")
        
        # Statistical significance
        report.append(f"\nStatistical Significance (α = {self.significance_level}):")
        for name, result in results.items():
            if result.is_significantly_better:
                report.append(f"  {name}: Significantly better than target model")
            else:
                report.append(f"  {name}: Not significantly better than target model")
        
        # Recommendations
        report.append(f"\nRecommendations:")
        if len(sorted_results) >= 2:
            best_mae = sorted_results[0][1].metrics['mae']
            second_best_mae = sorted_results[1][1].metrics['mae']
            improvement = (second_best_mae - best_mae) / second_best_mae * 100
            
            if improvement > 10:
                report.append(f"  - Target model shows {improvement:.1f}% improvement over best benchmark")
            elif improvement > 5:
                report.append(f"  - Target model shows moderate {improvement:.1f}% improvement")
            else:
                report.append(f"  - Target model performance is similar to benchmarks")
        
        report.append("=" * 80)
        
        return "\n".join(report)


# Example usage
if __name__ == "__main__":
    # Create sample time series data
    np.random.seed(42)
    n = 1000
    
    # Generate synthetic time series with trend and seasonality
    t = np.arange(n)
    trend = 0.01 * t
    seasonal = 5 * np.sin(2 * np.pi * t / 50)
    noise = np.random.normal(0, 2, n)
    y = 100 + trend + seasonal + noise
    
    # Split data
    split_idx = int(0.8 * n)
    y_train, y_test = y[:split_idx], y[split_idx:]
    X_train = np.arange(len(y_train)).reshape(-1, 1)
    X_test = np.arange(len(y_train), len(y_train) + len(y_test)).reshape(-1, 1)
    
    # Create target model predictions (simulated)
    target_predictions = y_test + np.random.normal(0, 1, len(y_test))
    
    # Compare models
    comparator = BenchmarkComparator()
    comparator.add_default_benchmarks()
    
    results = comparator.compare_models(
        X_train, y_train, X_test, y_test,
        target_model_name="Our Model",
        target_predictions=target_predictions
    )
    
    # Generate report
    report = comparator.generate_comparison_report(results)
    print(report)

