#!/usr/bin/env python3
"""
Multi-Timeframe Selective Ensemble System

Uses only the top 40 most important features identified through
feature importance analysis to avoid the curse of dimensionality.
"""

import numpy as np
import pandas as pd
import xgboost as xgb
from typing import Dict, List, Tuple, Optional
import logging
from pathlib import Path
import joblib
from sklearn.metrics import mean_absolute_error
import json

logger = logging.getLogger(__name__)


class SelectiveTimeframeSpecificModel:
    """
    XGBoost model trained on only the top 40 most important features.
    """

    def __init__(self, timeframe: int, model_dir: str = "models/mtfe_selective", 
                 selected_features_file: str = "selected_features.json"):
        self.timeframe = timeframe
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self.model = None
        self.feature_columns = None
        self.recent_accuracy = []
        self.selected_features = self._load_selected_features(selected_features_file)

    def _load_selected_features(self, features_file: str) -> List[str]:
        """Load the top features from JSON file."""
        try:
            with open(features_file, 'r') as f:
                data = json.load(f)
            return data['top_features']
        except Exception as e:
            logger.error(f"Could not load selected features: {e}")
            return []

    def _ensure_series(self, data: pd.DataFrame, col: str) -> pd.Series:
        """
        Ensure a column is a Series, handling duplicate column names.
        """
        if col not in data.columns:
            raise KeyError(f"Column {col} not found")
        
        column_data = data[col]
        
        if isinstance(column_data, pd.Series):
            return column_data
        elif isinstance(column_data, pd.DataFrame):
            # Handle duplicate column names that create DataFrames
            if column_data.shape[1] > 1:
                # Multiple columns with same name - sum them (should be identical)
                return column_data.sum(axis=1)
            else:
                # Single column - take it
                return column_data.iloc[:, 0]
        else:
            raise TypeError(f"Column {col} is neither Series nor DataFrame: {type(column_data)}")

    def get_features_for_timeframe(self, X: pd.DataFrame, timeframe: int) -> List[str]:
        """
        Get only the selected features that are relevant to this timeframe.
        """
        # Filter selected features to only those present in the data
        available_features = [f for f in self.selected_features if f in X.columns]
        
        logger.info(f"Available features in data: {len(available_features)}")
        logger.info(f"Sample available features: {available_features[:5]}")
        
        # For timeframe-specific features, include those for this timeframe
        timeframe_features = []
        for feature in available_features:
            # Include if it's a general feature or specific to this timeframe
            if f'_{timeframe}' in feature or not any(f'_{tf}' in feature for tf in [5, 20, 50, 200]):
                timeframe_features.append(feature)
        
        logger.info(f"Selected {len(timeframe_features)} features for timeframe {timeframe}")
        logger.info(f"Sample timeframe features: {timeframe_features[:5]}")
        
        if len(timeframe_features) == 0:
            logger.warning(f"No features selected for timeframe {timeframe}")
            logger.warning(f"Available features: {available_features[:10]}")
            logger.warning(f"Selected features: {self.selected_features[:10]}")
        
        return timeframe_features

    def train(self, X: pd.DataFrame, y: pd.Series, 
              params: Optional[Dict] = None):
        """Train model on selected features only."""

        all_features = self.get_features_for_timeframe(X, self.timeframe)

        if not all_features:
            logger.warning(f"No selected features found for timeframe {self.timeframe}")
            return

        # Create clean DataFrame with only Series columns
        X_clean = pd.DataFrame(index=X.index)
        
        logger.info(f"Processing {len(all_features)} features for training")
        
        for col in all_features:
            try:
                # Use helper function to ensure Series
                series_data = self._ensure_series(X, col)
                X_clean[col] = series_data
                logger.debug(f"Successfully processed feature: {col}")
            except Exception as e:
                logger.warning(f"Error processing column {col}: {e}, skipping")
                continue
        
        if X_clean.empty:
            logger.warning(f"No valid features after cleaning for timeframe {self.timeframe}")
            logger.warning(f"Selected features: {self.selected_features[:10]}")
            logger.warning(f"Available features in data: {list(X.columns)[:10]}")
            return
            
        X_filtered = X_clean.dropna()
        y_filtered = y.loc[X_filtered.index]

        if len(X_filtered) == 0:
            logger.warning(f"No valid data for timeframe {self.timeframe}")
            return

        # Ensure all features are numeric (XGBoost requirement)
        for col in X_filtered.columns:
            try:
                if X_filtered[col].dtype == 'object':
                    logger.warning(f"Converting categorical column {col} to numeric")
                    X_filtered[col] = pd.to_numeric(X_filtered[col], errors='coerce')
            except Exception as e:
                logger.error(f"Error processing column {col}: {e}")
                raise
        
        # Remove any remaining non-numeric columns
        numeric_cols = X_filtered.select_dtypes(include=[np.number]).columns
        X_filtered = X_filtered[numeric_cols]
        
        # Update feature columns to only include numeric ones
        self.feature_columns = [col for col in all_features if col in numeric_cols]

        if len(self.feature_columns) == 0:
            logger.warning(f"No numeric features found for timeframe {self.timeframe}")
            return

        # XGBoost parameters optimized for direction prediction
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

        logger.info(f"Trained Selective model for timeframe {self.timeframe} "
                   f"with {len(self.feature_columns)} features")

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """Make predictions using selected features only."""
        if self.model is None:
            raise ValueError("Model not trained")

        # Handle missing features
        missing_features = [f for f in self.feature_columns if f not in X.columns]
        if missing_features:
            logger.warning(f"Missing {len(missing_features)} features for TF {self.timeframe}")
            for feat in missing_features:
                X[feat] = 0

        # Create clean DataFrame with only Series columns
        X_clean = pd.DataFrame(index=X.index)
        
        for col in self.feature_columns:
            try:
                # Use helper function to ensure Series
                series_data = self._ensure_series(X, col)
                X_clean[col] = series_data
            except Exception as e:
                logger.warning(f"Error processing column {col} for prediction: {e}, using 0")
                X_clean[col] = 0
        
        return self.model.predict(X_clean)

    def save(self):
        """Save model to disk."""
        model_path = self.model_dir / f"selective_xgboost_tf_{self.timeframe}.pkl"
        joblib.dump(self, model_path)
        logger.info(f"Saved Selective model to {model_path}")

    @classmethod
    def load(cls, timeframe: int, model_dir: str = "models/mtfe_selective"):
        """Load model from disk."""
        model_path = Path(model_dir) / f"selective_xgboost_tf_{timeframe}.pkl"
        if not model_path.exists():
            raise FileNotFoundError(f"Selective model not found: {model_path}")
        return joblib.load(model_path)


class SelectiveEnsembleWeightManager:
    """
    Manages adaptive weighting for Selective multi-timeframe ensemble.
    """

    def __init__(self, timeframes: List[int], optimal_weights_file: str = "optimal_ensemble_weights.json"):
        self.timeframes = timeframes
        self.performance_history = {tf: [] for tf in timeframes}
        self.weights = {tf: 1.0 / len(timeframes) for tf in timeframes}
        self.optimal_weights = self._load_optimal_weights(optimal_weights_file)

    def _load_optimal_weights(self, weights_file: str) -> Dict[int, float]:
        """Load optimal weights from file."""
        try:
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
                    'count': len(self.performance_history[tf])
                }
            else:
                summary[tf] = {'accuracy': 0.0, 'count': 0}
        return summary


class MultiTimeframeSelectiveEnsemble:
    """
    Ensemble of SelectiveTimeframeSpecificModel models using only top features.
    """

    def __init__(self, timeframes: List[int], model_dir: str = "models/mtfe_selective"):
        self.timeframes = timeframes
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        
        # Load selected features
        self.selected_features = self._load_selected_features()
        
        self.models: Dict[int, SelectiveTimeframeSpecificModel] = {
            tf: SelectiveTimeframeSpecificModel(tf, model_dir) for tf in timeframes
        }
        self.weight_manager = SelectiveEnsembleWeightManager(timeframes)
        logger.info(f"Initialized Selective Multi-Timeframe Ensemble with timeframes: {timeframes}")
        logger.info(f"Using {len(self.selected_features)} selected features")

    def _load_selected_features(self) -> List[str]:
        """Load the top features from JSON file."""
        try:
            with open('selected_features.json', 'r') as f:
                data = json.load(f)
            return data['top_features']
        except Exception as e:
            logger.error(f"Could not load selected features: {e}")
            return []

    def train(self, data: pd.DataFrame, target_col: str = 'target'):
        """Train individual models for each timeframe."""
        logger.info("Training Selective multi-timeframe ensemble...")
        
        # Ensure all features are generated before training
        from main_production_system.core.advanced_directional_features import AdvancedDirectionalFeatures
        feature_engine = AdvancedDirectionalFeatures()
        
        # Generate all features
        if 'kdj_k_5' not in data.columns:
            logger.info("Generating complete feature set for training...")
            kdj_features = feature_engine.create_multi_timeframe_kdj_indicators(data)
            data_with_kdj = pd.concat([data, kdj_features], axis=1)
            consensus_features = feature_engine.create_multi_timeframe_kdj_consensus_features(data_with_kdj)
            data_with_consensus = pd.concat([data_with_kdj, consensus_features], axis=1)
            advanced_features = feature_engine.create_advanced_directional_features(data_with_consensus)
            data = pd.concat([data_with_consensus, advanced_features], axis=1)
            
        # Apply feature weighting
        data_weighted = feature_engine.apply_feature_weights(data.drop(columns=[target_col], errors='ignore'))
        data_weighted[target_col] = data[target_col]

        X = data_weighted.drop(columns=[target_col])
        y = data_weighted[target_col]
        
        logger.info(f"Training on {len(X.columns)} total features, selecting top 40")

        for tf, model in self.models.items():
            logger.info(f"Training Selective model for timeframe {tf}...")
            model.train(X, y)
            model.save()
        logger.info("All Selective timeframe models trained successfully")

    def predict(self, data: pd.DataFrame, 
                regime: str = 'MEDIUM', 
                method: str = 'optimal',
                return_details: bool = False) -> Dict:
        """
        Generate ensemble prediction using selected features only.
        """
        
        # Ensure all features are generated before prediction
        from main_production_system.core.advanced_directional_features import AdvancedDirectionalFeatures
        feature_engine = AdvancedDirectionalFeatures()
        
        if 'kdj_k_5' not in data.columns:
            logger.warning("Generating features for prediction...")
            kdj_features = feature_engine.create_multi_timeframe_kdj_indicators(data)
            data_with_kdj = pd.concat([data, kdj_features], axis=1)
            consensus_features = feature_engine.create_multi_timeframe_kdj_consensus_features(data_with_kdj)
            data_with_consensus = pd.concat([data_with_kdj, consensus_features], axis=1)
            advanced_features = feature_engine.create_advanced_directional_features(data_with_consensus)
            data = pd.concat([data_with_consensus, advanced_features], axis=1)

        # Apply feature weighting
        data_weighted = feature_engine.apply_feature_weights(data)

        individual_predictions = {}
        for tf, model in self.models.items():
            try:
                individual_predictions[tf] = model.predict(data_weighted.tail(1))[0]
            except Exception as e:
                logger.error(f"Error predicting with TF {tf}: {e}")
                individual_predictions[tf] = 0.0

        weights = self.weight_manager.calculate_weights(regime, method)

        ensemble_prediction = sum(
            individual_predictions.get(tf, 0.0) * weights.get(tf, 0.0)
            for tf in self.timeframes
        )

        result = {'ensemble_prediction': ensemble_prediction}
        if return_details:
            result['individual_predictions'] = individual_predictions
            result['weights'] = weights
        
        return result

    def update_performance(self, timeframe: int, correct: bool):
        """Update performance history for a timeframe."""
        self.weight_manager.update_performance(timeframe, correct)

    def get_performance_summary(self) -> Dict:
        """Get performance summary for all timeframes."""
        return self.weight_manager.get_performance_summary()
