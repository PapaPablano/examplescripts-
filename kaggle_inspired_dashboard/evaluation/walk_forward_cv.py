"""
Walk-Forward Time Series Cross-Validation
Blueprint Section 3.3: Training Strategy Best Practices

Structure:
  - Train: Jan-Aug, Validate: Sep
  - Train: Jan-Sep, Validate: Oct
  - Train: Jan-Oct, Validate: Nov
"""

import numpy as np
import pandas as pd
from typing import List, Tuple, Dict
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import logging

logger = logging.getLogger(__name__)


class WalkForwardCV:
    """
    Walk-forward cross-validation for time series
    NEVER shuffles data - maintains temporal order
    """

    def __init__(
        self,
        n_splits: int = 5,
        test_size: int = 28,  # 28 days as per M5 Kaggle competition
        gap: int = 0,  # Gap between train/test to prevent leakage
    ):
        """
        Args:
            n_splits: Number of validation folds
            test_size: Size of test window (days)
            gap: Days to skip between train and test
        """
        self.n_splits = n_splits
        self.test_size = test_size
        self.gap = gap

        logger.info(
            f"Walk-Forward CV: {n_splits} splits, {test_size} days test, {gap} days gap"
        )

    def split(self, X: pd.DataFrame) -> List[Tuple[np.ndarray, np.ndarray]]:
        """
        Generate train/test indices for walk-forward validation

        Returns:
            List of (train_idx, test_idx) tuples
        """

        n_samples = len(X)
        splits = []

        # Calculate initial training window
        initial_train_size = n_samples - (self.n_splits * self.test_size)

        if initial_train_size < self.test_size:
            raise ValueError(
                f"Not enough data! Need at least {self.n_splits * self.test_size * 2} samples"
            )

        for i in range(self.n_splits):
            # Train: from start to current position
            train_end = initial_train_size + (i * self.test_size) - self.gap
            train_idx = np.arange(0, train_end)

            # Test: next window after gap
            test_start = train_end + self.gap
            test_end = test_start + self.test_size
            test_idx = np.arange(test_start, min(test_end, n_samples))

            splits.append((train_idx, test_idx))

            logger.debug(f"Fold {i+1}: Train={len(train_idx)}, Test={len(test_idx)}")

        return splits

    def validate(
        self, model, X: pd.DataFrame, y: pd.Series, verbose: bool = True
    ) -> Dict:
        """
        Perform walk-forward validation

        Args:
            model: Model with fit() and predict() methods
            X: Feature matrix
            y: Target variable
            verbose: Print fold results

        Returns:
            Dict with metrics for each fold + averages
        """

        results = {
            "mae": [],
            "rmse": [],
            "r2": [],
            "mape": [],
            "directional_accuracy": [],
        }

        splits = self.split(X)

        for fold_idx, (train_idx, test_idx) in enumerate(splits):
            # Split data
            X_train = X.iloc[train_idx]
            X_test = X.iloc[test_idx]
            y_train = y.iloc[train_idx]
            y_test = y.iloc[test_idx]

            # Train model
            model.fit(X_train, y_train)

            # Predict
            y_pred = model.predict(X_test)

            # Calculate metrics
            mae = mean_absolute_error(y_test, y_pred)
            rmse = np.sqrt(mean_squared_error(y_test, y_pred))
            r2 = r2_score(y_test, y_pred)
            mape = np.mean(np.abs((y_test - y_pred) / y_test)) * 100

            # Directional accuracy (Blueprint Section 3.3)
            if len(y_test) > 1:
                direction_actual = np.diff(y_test) > 0
                direction_pred = np.diff(y_pred) > 0
                dir_accuracy = np.mean(direction_actual == direction_pred)
            else:
                dir_accuracy = np.nan

            results["mae"].append(mae)
            results["rmse"].append(rmse)
            results["r2"].append(r2)
            results["mape"].append(mape)
            results["directional_accuracy"].append(dir_accuracy)

            if verbose:
                logger.info(
                    f"Fold {fold_idx+1}/{self.n_splits}: "
                    f"MAE={mae:.4f}, RMSE={rmse:.4f}, R²={r2:.4f}, "
                    f"Dir Acc={dir_accuracy:.2%}"
                )

        # Calculate averages
        summary = {
            "mae_mean": np.mean(results["mae"]),
            "mae_std": np.std(results["mae"]),
            "rmse_mean": np.mean(results["rmse"]),
            "rmse_std": np.std(results["rmse"]),
            "r2_mean": np.mean(results["r2"]),
            "r2_std": np.std(results["r2"]),
            "mape_mean": np.mean(results["mape"]),
            "directional_accuracy_mean": np.nanmean(results["directional_accuracy"]),
            "fold_results": results,
        }

        if verbose:
            logger.info(f"\n{'='*60}")
            logger.info(f"Walk-Forward CV Summary:")
            logger.info(f"  MAE:  {summary['mae_mean']:.4f} ± {summary['mae_std']:.4f}")
            logger.info(
                f"  RMSE: {summary['rmse_mean']:.4f} ± {summary['rmse_std']:.4f}"
            )
            logger.info(f"  R²:   {summary['r2_mean']:.4f} ± {summary['r2_std']:.4f}")
            logger.info(f"  Dir Acc: {summary['directional_accuracy_mean']:.2%}")
            logger.info(f"{'='*60}\n")

        return summary


def directional_accuracy(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """
    Calculate directional accuracy (trend prediction)
    Blueprint Section 3.3: Time Series Specific Metrics

    Returns:
        Percentage of correct direction predictions
    """
    if len(y_true) < 2:
        return np.nan

    direction_true = np.diff(y_true) > 0
    direction_pred = np.diff(y_pred) > 0

    return np.mean(direction_true == direction_pred)
