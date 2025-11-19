#!/usr/bin/env python3
"""
Multi-Timeframe KDJ Ensemble System

Implements separate XGBoost models for different temporal resolutions
with KDJ-based features and adaptive weighting based on performance.
"""

import numpy as np
import pandas as pd
import xgboost as xgb
from typing import Dict, List, Tuple, Optional
import logging
from pathlib import Path
import joblib
from sklearn.metrics import mean_absolute_error

logger = logging.getLogger(__name__)


class KDJTimeframeSpecificModel:
    """
    XGBoost model trained on KDJ-based timeframe features.
    """

    def __init__(self, timeframe: int, model_dir: str = "models/mtfe_kdj"):
        self.timeframe = timeframe
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self.model = None
        self.feature_columns = None
        self.recent_accuracy = []

    def train(self, X: pd.DataFrame, y: pd.Series, 
             params: Optional[Dict] = None):
        """Train model on KDJ timeframe-specific features."""

        # Filter KDJ features relevant to this timeframe
        kdj_features = []
        for col in X.columns:
            # Include KDJ features for this timeframe and consensus features
            if f'_{self.timeframe}' in col and 'kdj' in col:
                kdj_features.append(col)
            elif 'kdj_tf_consensus' in col or 'kdj_tf_' in col:
                kdj_features.append(col)

        if not kdj_features:
            logger.warning(f"No KDJ features found for timeframe {self.timeframe}")
            return

        X_filtered = X[kdj_features].dropna()
        y_filtered = y.loc[X_filtered.index]

        self.feature_columns = kdj_features

        # XGBoost parameters optimized for KDJ-based direction prediction
        if params is None:
            params = {
                'objective': 'reg:squarederror',
                'max_depth': 6,
                'learning_rate': 0.1,
                'n_estimators': 200,
                'min_child_weight': 3,
                'reg_alpha': 0.1,
                'reg_lambda': 1.0,
                'random_state': 42
            }

        self.model = xgb.XGBRegressor(**params)
        self.model.fit(X_filtered, y_filtered)

        logger.info(f"Trained KDJ model for timeframe {self.timeframe} "
                   f"with {len(kdj_features)} features")

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """Make predictions."""
        if self.model is None:
            raise ValueError("Model not trained")

        # Handle missing features
        missing_features = [f for f in self.feature_columns if f not in X.columns]
        if missing_features:
            logger.warning(f"Missing {len(missing_features)} KDJ features for TF {self.timeframe}")
            for feat in missing_features:
                X[feat] = 0

        X_filtered = X[self.feature_columns]
        return self.model.predict(X_filtered)

    def save(self):
        """Save model to disk."""
        model_path = self.model_dir / f"kdj_xgboost_tf_{self.timeframe}.pkl"
        joblib.dump(self, model_path)
        logger.info(f"Saved KDJ model to {model_path}")

    @classmethod
    def load(cls, timeframe: int, model_dir: str = "models/mtfe_kdj"):
        """Load model from disk."""
        model_path = Path(model_dir) / f"kdj_xgboost_tf_{timeframe}.pkl"
        if not model_path.exists():
            raise FileNotFoundError(f"KDJ model not found: {model_path}")
        return joblib.load(model_path)


class KDJEnsembleWeightManager:
    """
    Manages adaptive weighting for KDJ multi-timeframe ensemble.
    """

    def __init__(self, timeframes: List[int], optimal_weights_file: str = "optimal_ensemble_weights.json"):
        self.timeframes = timeframes
        self.performance_history = {tf: [] for tf in timeframes}
        self.weights = {tf: 1.0 / len(timeframes) for tf in timeframes}
        self.optimal_weights = self._load_optimal_weights(optimal_weights_file)

    def _load_optimal_weights(self, weights_file: str) -> Dict[int, float]:
        """Load optimal weights from file."""
        try:
            import json
            with open(weights_file, 'r') as f:
                data = json.load(f)
            optimal_weights = {int(k): v for k, v in data['optimal_weights'].items()}
            logger.info(f"Loaded optimal weights: {optimal_weights}")
            return optimal_weights
        except (FileNotFoundError, KeyError, ValueError) as e:
            logger.warning(f"Could not load optimal weights from {weights_file}: {e}")
            # Return equal weights as fallback
            return {tf: 1.0 / len(self.timeframes) for tf in self.timeframes}

    def calculate_weights(self, 
                         regime: str,
                         method: str = 'adaptive') -> Dict[int, float]:
        """Calculate weights for each timeframe."""

        if method == 'optimal':
            # Use pre-optimized weights
            return self.optimal_weights.copy()

        elif method == 'static':
            return {tf: 1.0 / len(self.timeframes) for tf in self.timeframes}

        elif method == 'performance':
            weights = {}
            for tf in self.timeframes:
                if len(self.performance_history[tf]) > 0:
                    recent = self.performance_history[tf][-20:]
                    weights[tf] = np.mean(recent)
                else:
                    weights[tf] = 0.5

            total = sum(weights.values())
            if total > 0:
                return {tf: w/total for tf, w in weights.items()}
            else:
                return {tf: 1.0 / len(self.timeframes) for tf in self.timeframes}

        elif method == 'regime':
            base_weights = self.calculate_weights(regime, 'performance')

            sorted_tfs = sorted(self.timeframes)
            n_tf = len(sorted_tfs)

            if regime == 'LOW':
                factors = np.linspace(0.5, 1.5, n_tf)
            elif regime == 'HIGH':
                factors = np.linspace(1.5, 0.5, n_tf)
            else:
                factors = np.ones(n_tf)

            regime_factors = {tf: factor for tf, factor in zip(sorted_tfs, factors)}

            adjusted = {}
            for tf in self.timeframes:
                adjusted[tf] = base_weights.get(tf, 0.25) * regime_factors.get(tf, 1.0)

            total = sum(adjusted.values())
            if total > 0:
                return {tf: w/total for tf, w in adjusted.items()}
            else:
                return {tf: 1.0 / len(self.timeframes) for tf in self.timeframes}

        else:  # adaptive
            return self.calculate_weights(regime, 'regime')

    def update_performance(self, timeframe: int, correct: bool):
        """Update performance history for a timeframe."""
        self.performance_history[timeframe].append(1.0 if correct else 0.0)

        if len(self.performance_history[timeframe]) > 100:
            self.performance_history[timeframe] = \
                self.performance_history[timeframe][-100:]

    def get_performance_summary(self) -> Dict:
        """Get performance summary for all timeframes."""
        summary = {}
        for tf in self.timeframes:
            if len(self.performance_history[tf]) > 0:
                summary[tf] = {
                    'accuracy': np.mean(self.performance_history[tf]),
                    'n_predictions': len(self.performance_history[tf]),
                    'current_weight': self.weights[tf]
                }
        return summary


class MultiTimeframeKDJEnsemble:
    """
    Main KDJ-based ensemble class combining multiple timeframe models.
    """

    def __init__(self, 
                 timeframes: List[int] = [5, 20, 50, 200],
                 model_dir: str = "models/mtfe_kdj"):
        """Initialize KDJ multi-timeframe ensemble."""
        self.timeframes = timeframes
        self.model_dir = model_dir
        self.models = {tf: KDJTimeframeSpecificModel(tf, model_dir) 
                      for tf in timeframes}
        self.weight_manager = KDJEnsembleWeightManager(timeframes)
        self.is_trained = False

        logger.info(f"Initialized KDJ Multi-Timeframe Ensemble with timeframes: {timeframes}")

    def train(self, data: pd.DataFrame, target_col: str = 'target'):
        """Train all KDJ timeframe-specific models."""
        logger.info("Training KDJ multi-timeframe ensemble...")

        feature_cols = [col for col in data.columns 
                       if col not in ['timestamp', target_col, 'time']]
        X = data[feature_cols]
        y = data[target_col]

        for tf, model in self.models.items():
            logger.info(f"Training KDJ model for timeframe {tf}...")
            model.train(X, y)
            model.save()

        self.is_trained = True
        logger.info("All KDJ timeframe models trained successfully")

    def predict(self, 
               data: pd.DataFrame,
               regime: str = 'MEDIUM',
               method: str = 'optimal',
               return_details: bool = False) -> Dict:
        """Make KDJ ensemble prediction."""
        if not self.is_trained:
            raise ValueError("KDJ ensemble must be trained before predictions")

        feature_cols = [col for col in data.columns 
                       if col not in ['timestamp', 'target', 'time']]
        X = data[feature_cols]

        predictions = {}
        for tf, model in self.models.items():
            try:
                pred = model.predict(X)
                predictions[tf] = pred[-1] if len(pred) > 0 else 0.0
            except Exception as e:
                logger.warning(f"KDJ prediction failed for TF {tf}: {e}")
                predictions[tf] = 0.0

        weights = self.weight_manager.calculate_weights(regime, method)

        ensemble_pred = sum(predictions[tf] * weights[tf] 
                          for tf in self.timeframes)

        result = {
            'ensemble_prediction': ensemble_pred,
            'regime': regime,
            'method': method
        }

        if return_details:
            result['individual_predictions'] = predictions
            result['weights'] = weights
            result['timeframe_consensus'] = np.std(list(predictions.values()))

        return result

    def update_performance(self, predictions: Dict, actual: float):
        """Update performance metrics after prediction."""
        if 'individual_predictions' not in predictions:
            return

        for tf in self.timeframes:
            if tf in predictions['individual_predictions']:
                tf_pred = predictions['individual_predictions'][tf]
                tf_correct = (np.sign(tf_pred) == np.sign(actual))
                self.weight_manager.update_performance(tf, tf_correct)

    def get_performance_summary(self) -> Dict:
        """Get performance summary for each timeframe."""
        return self.weight_manager.get_performance_summary()

    def load_models(self) -> bool:
        """Load pre-trained KDJ models from disk."""
        loaded = 0
        for tf in self.timeframes:
            try:
                self.models[tf] = KDJTimeframeSpecificModel.load(tf, self.model_dir)
                loaded += 1
                logger.info(f"Loaded KDJ model for timeframe {tf}")
            except FileNotFoundError:
                logger.warning(f"KDJ model not found for timeframe {tf}")

        self.is_trained = loaded > 0
        return self.is_trained

    def save_ensemble(self):
        """Save entire KDJ ensemble."""
        for model in self.models.values():
            model.save()

        weight_path = Path(self.model_dir) / "kdj_weight_manager.pkl"
        joblib.dump(self.weight_manager, weight_path)
        logger.info(f"Saved KDJ ensemble to {self.model_dir}")


if __name__ == "__main__":
    print("Multi-Timeframe KDJ Ensemble System")
    print("=" * 60)
    print("This module provides:")
    print("  1. KDJTimeframeSpecificModel: KDJ-based timeframe models")
    print("  2. KDJEnsembleWeightManager: Adaptive weighting")
    print("  3. MultiTimeframeKDJEnsemble: Complete KDJ ensemble")
    print()
    print("See train_multi_timeframe_kdj_system.py for usage example")
