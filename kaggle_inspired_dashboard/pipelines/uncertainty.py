#!/usr/bin/env python3
"""
Uncertainty Quantification Module
Implements ensemble-based confidence intervals and model disagreement metrics.
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple
from scipy import stats

logger = logging.getLogger(__name__)


class UncertaintyQuantifier:
    """
    Compute prediction uncertainty using ensemble disagreement.
    Based on model variance and bootstrap methods.
    """

    def __init__(self, confidence_levels: List[float] = None):
        """
        Initialize uncertainty quantifier.

        Args:
            confidence_levels: List of confidence levels (e.g., [0.80, 0.95, 0.99])
        """
        self.confidence_levels = confidence_levels or [0.80, 0.95]

    def compute_ensemble_uncertainty(
        self, predictions: Dict[str, np.ndarray]
    ) -> Dict[str, np.ndarray]:
        """
        Compute uncertainty from ensemble model disagreement.

        Args:
            predictions: Dict mapping model names to prediction arrays

        Returns:
            Dict with mean, std, and confidence intervals
        """
        if not predictions:
            logger.warning("No predictions provided for uncertainty computation")
            return {}

        # Stack predictions
        pred_array = np.array(list(predictions.values()))

        # Ensemble statistics
        mean_pred = np.mean(pred_array, axis=0)
        std_pred = np.std(pred_array, axis=0)

        # Coefficient of variation (normalized uncertainty)
        cv = std_pred / (np.abs(mean_pred) + 1e-8)

        result = {"mean": mean_pred, "std": std_pred, "cv": cv}

        # Compute confidence intervals
        for conf_level in self.confidence_levels:
            z_score = stats.norm.ppf((1 + conf_level) / 2)

            lower = mean_pred - z_score * std_pred
            upper = mean_pred + z_score * std_pred

            conf_pct = int(conf_level * 100)
            result[f"lower_{conf_pct}"] = lower
            result[f"upper_{conf_pct}"] = upper

        logger.info(
            "Computed uncertainty for %d predictions with %d models",
            len(mean_pred),
            len(predictions),
        )

        return result

    def bootstrap_uncertainty(
        self, predictions: np.ndarray, n_bootstrap: int = 1000
    ) -> Dict[str, np.ndarray]:
        """
        Estimate uncertainty using bootstrap resampling.

        Args:
            predictions: Array of predictions
            n_bootstrap: Number of bootstrap samples

        Returns:
            Dict with bootstrapped confidence intervals
        """
        n_samples = len(predictions)
        bootstrap_means = []

        for _ in range(n_bootstrap):
            # Resample with replacement
            indices = np.random.choice(n_samples, size=n_samples, replace=True)
            bootstrap_sample = predictions[indices]
            bootstrap_means.append(np.mean(bootstrap_sample))

        bootstrap_means = np.array(bootstrap_means)

        result = {}
        for conf_level in self.confidence_levels:
            alpha = 1 - conf_level
            lower_percentile = (alpha / 2) * 100
            upper_percentile = (1 - alpha / 2) * 100

            conf_pct = int(conf_level * 100)
            result[f"lower_{conf_pct}"] = np.percentile(
                bootstrap_means, lower_percentile
            )
            result[f"upper_{conf_pct}"] = np.percentile(
                bootstrap_means, upper_percentile
            )

        logger.info("Bootstrapped uncertainty with %d samples", n_bootstrap)
        return result

    def prediction_intervals_from_residuals(
        self, residuals: np.ndarray, mean_prediction: np.ndarray
    ) -> Dict[str, np.ndarray]:
        """
        Compute prediction intervals from historical residuals.

        Args:
            residuals: Historical prediction errors
            mean_prediction: Point predictions

        Returns:
            Dict with prediction intervals
        """
        residual_std = np.std(residuals)

        result = {}
        for conf_level in self.confidence_levels:
            z_score = stats.norm.ppf((1 + conf_level) / 2)

            conf_pct = int(conf_level * 100)
            result[f"lower_{conf_pct}"] = mean_prediction - z_score * residual_std
            result[f"upper_{conf_pct}"] = mean_prediction + z_score * residual_std

        return result

    def calibrate_uncertainty(
        self,
        predictions: np.ndarray,
        actuals: np.ndarray,
        intervals: Dict[str, np.ndarray],
    ) -> Dict[str, float]:
        """
        Check calibration of uncertainty estimates.

        Args:
            predictions: Model predictions
            actuals: Actual values
            intervals: Dict with confidence intervals

        Returns:
            Dict with calibration metrics
        """
        calibration = {}

        for conf_level in self.confidence_levels:
            conf_pct = int(conf_level * 100)
            lower = intervals[f"lower_{conf_pct}"]
            upper = intervals[f"upper_{conf_pct}"]

            # Check if actuals fall within intervals
            within_interval = (actuals >= lower) & (actuals <= upper)
            coverage = np.mean(within_interval)

            # Interval width
            avg_width = np.mean(upper - lower)

            calibration[f"coverage_{conf_pct}"] = coverage
            calibration[f"avg_width_{conf_pct}"] = avg_width
            calibration[f"calibration_error_{conf_pct}"] = abs(coverage - conf_level)

        logger.info("Calibration metrics computed: %s", calibration)
        return calibration


class EnsembleUncertaintyModel:
    """
    Extended ensemble model with uncertainty quantification.
    """

    def __init__(self, models: Dict, weights: Dict = None):
        """
        Initialize ensemble with uncertainty.

        Args:
            models: Dict of model name -> model object
            weights: Dict of model name -> weight
        """
        self.models = models
        self.weights = weights or {name: 1.0 / len(models) for name in models}
        self.uncertainty_quantifier = UncertaintyQuantifier()
        logger.info("Initialized ensemble with %d models", len(models))

    def predict_with_uncertainty(
        self, X: pd.DataFrame
    ) -> Tuple[np.ndarray, Dict[str, np.ndarray]]:
        """
        Generate predictions with uncertainty estimates.

        Args:
            X: Feature DataFrame

        Returns:
            Tuple of (mean_prediction, uncertainty_dict)
        """
        # Get predictions from each model
        predictions = {}
        for name, model in self.models.items():
            try:
                pred = model.predict(X)
                predictions[name] = pred
                logger.debug("Model %s generated %d predictions", name, len(pred))
            except Exception as e:
                logger.warning("Model %s prediction failed: %s", name, e)

        if not predictions:
            logger.error("All models failed to generate predictions")
            return None, None

        # Compute weighted ensemble
        weighted_pred = np.zeros_like(list(predictions.values())[0], dtype=float)
        for name, pred in predictions.items():
            weighted_pred += self.weights[name] * pred

        # Compute uncertainty
        uncertainty = self.uncertainty_quantifier.compute_ensemble_uncertainty(
            predictions
        )

        logger.info("Ensemble prediction complete with uncertainty estimates")
        return weighted_pred, uncertainty

    def backtest_with_uncertainty(self, X: pd.DataFrame, y: pd.Series) -> Dict:
        """
        Backtest with uncertainty calibration.

        Args:
            X: Features
            y: Actual values

        Returns:
            Dict with backtest results including calibration
        """
        predictions, uncertainty = self.predict_with_uncertainty(X)

        if predictions is None:
            return {}

        # Basic metrics
        errors = y.values - predictions
        mae = np.mean(np.abs(errors))
        rmse = np.sqrt(np.mean(errors**2))
        mape = np.mean(np.abs(errors / y.values)) * 100

        # Calibration
        calibration = self.uncertainty_quantifier.calibrate_uncertainty(
            predictions, y.values, uncertainty
        )

        results = {
            "mae": float(mae),
            "rmse": float(rmse),
            "mape": float(mape),
            "mean_std": float(np.mean(uncertainty["std"])),
            "mean_cv": float(np.mean(uncertainty["cv"])),
            **calibration,
        }

        logger.info(
            "Backtest complete: MAE=%.2f, RMSE=%.2f, MAPE=%.2f%%", mae, rmse, mape
        )
        return results
