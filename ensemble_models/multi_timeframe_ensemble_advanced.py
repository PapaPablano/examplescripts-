#!/usr/bin/env python3
"""
Multi-Timeframe Advanced Ensemble System

Extends the KDJ ensemble architecture to include ALL advanced directional features
while preserving the validated KDJ-only baseline for scientific comparison.

This implementation includes:
1. Multi-timeframe KDJ indicators
2. KDJ consensus features  
3. Volume confirmation features (1.3x weighted)
4. Momentum divergence features (1.4x weighted)
5. Price action patterns (1.1x weighted)
6. Regime transition signals (1.2x weighted)
7. Advanced MACD features (1.0x weighted)
8. Bollinger Band features (0.9x weighted)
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


class AdvancedTimeframeSpecificModel:
    """
    XGBoost model trained on ALL features (KDJ + Advanced Directional).
    
    This is the key difference from KDJTimeframeSpecificModel - it includes
    all advanced directional features, not just KDJ indicators.
    """

    def __init__(self, timeframe: int, model_dir: str = "models/mtfe_advanced"):
        self.timeframe = timeframe
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self.model = None
        self.feature_columns = None
        self.recent_accuracy = []

    def _ensure_series(self, data: pd.DataFrame, col: str) -> pd.Series:
        """
        Ensure a column is a Series, handling duplicate column names.
        
        Args:
            data: DataFrame containing the column
            col: Column name to extract
            
        Returns:
            Series version of the column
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
        Get ALL relevant features for this timeframe.
        
        This is the critical difference from KDJ-only approach:
        includes timeframe-specific features PLUS all advanced directional features.
        """
        features = []
        
        # 1. Timeframe-specific KDJ features
        for col in X.columns:
            if f'_{timeframe}' in col and 'kdj' in col:
                features.append(col)
        
        # 2. Consensus features (all timeframes benefit)
        for col in X.columns:
            if 'kdj_tf_consensus' in col or 'kdj_tf_' in col:
                features.append(col)
        
        # 3. ADVANCED FEATURES (THIS WAS MISSING IN KDJ-ONLY!)
        advanced_patterns = [
            'volume_', 'divergence', 'engulfing', 'higher_', 
            'lower_', 'regime_', 'macd_', 'bb_', 'momentum', 'volatility',
            'bullish_', 'bearish_', 'rsi_', 'bollinger', 'trend_'
        ]
        
        for col in X.columns:
            if any(pattern in col.lower() for pattern in advanced_patterns):
                # Skip categorical features that XGBoost can't handle
                if col.lower() in ['volatility_regime']:
                    continue
                features.append(col)
        
        # 4. Basic technical indicators (if not already included)
        basic_patterns = ['ma_', 'std_', 'rsi_', 'macd_', 'bb_']
        for col in X.columns:
            if any(pattern in col.lower() for pattern in basic_patterns):
                if col not in features:  # Avoid duplicates
                    features.append(col)
        
        logger.info(f"Selected {len(features)} features for timeframe {timeframe}")
        return features

    def train(self, X: pd.DataFrame, y: pd.Series, 
             params: Optional[Dict] = None):
        """Train model on ALL features (KDJ + Advanced)."""

        # Get ALL relevant features for this timeframe
        all_features = self.get_features_for_timeframe(X, self.timeframe)

        if not all_features:
            logger.warning(f"No features found for timeframe {self.timeframe}")
            return

        # Filter out any columns that are DataFrames (multi-column) instead of Series
        valid_features = []
        for col in all_features:
            if col in X.columns:
                if isinstance(X[col], pd.Series):
                    valid_features.append(col)
                else:
                    logger.warning(f"Skipping multi-column feature: {col} (type: {type(X[col])})")
            else:
                logger.warning(f"Feature not found: {col}")
        
        if not valid_features:
            logger.warning(f"No valid single-column features found for timeframe {self.timeframe}")
            return
        
        # Create a clean DataFrame with only Series columns
        # Handle duplicate columns that create DataFrames instead of Series
        X_clean = pd.DataFrame(index=X.index)
        
        for col in valid_features:
            try:
                # Use helper function to ensure Series
                series_data = self._ensure_series(X, col)
                X_clean[col] = series_data
            except Exception as e:
                logger.warning(f"Error processing column {col}: {e}, skipping")
                continue
        
        if X_clean.empty:
            logger.warning(f"No valid features after cleaning for timeframe {self.timeframe}")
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
                logger.error(f"Column type: {type(X_filtered[col])}")
                logger.error(f"Column shape: {X_filtered[col].shape if hasattr(X_filtered[col], 'shape') else 'No shape'}")
                raise
        
        # Remove any remaining non-numeric columns
        numeric_cols = X_filtered.select_dtypes(include=[np.number]).columns
        X_filtered = X_filtered[numeric_cols]
        
        # Update feature columns to only include numeric ones
        valid_features = [col for col in valid_features if col in numeric_cols]
        self.feature_columns = valid_features

        # XGBoost parameters optimized for advanced directional prediction
        if params is None:
            params = {
                'objective': 'reg:squarederror',
                'max_depth': 8,  # Slightly deeper for more complex features
                'learning_rate': 0.08,  # Slightly lower for stability
                'n_estimators': 300,  # More trees for complex feature interactions
                'min_child_weight': 2,
                'reg_alpha': 0.05,  # Less regularization for advanced features
                'reg_lambda': 0.8,
                'subsample': 0.9,
                'colsample_bytree': 0.8,
                'random_state': 42
            }

        self.model = xgb.XGBRegressor(**params)
        self.model.fit(X_filtered, y_filtered)

        logger.info(f"Trained Advanced model for timeframe {self.timeframe} "
                   f"with {len(all_features)} features")

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """Make predictions using all features."""
        if self.model is None:
            raise ValueError("Model not trained")

        # Handle missing features
        missing_features = [f for f in self.feature_columns if f not in X.columns]
        if missing_features:
            logger.warning(f"Missing {len(missing_features)} features for TF {self.timeframe}")
            for feat in missing_features:
                X[feat] = 0

        # Create clean DataFrame with only Series columns (handle duplicate columns)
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
        model_path = self.model_dir / f"advanced_xgboost_tf_{self.timeframe}.pkl"
        joblib.dump(self, model_path)
        logger.info(f"Saved Advanced model to {model_path}")

    @classmethod
    def load(cls, timeframe: int, model_dir: str = "models/mtfe_advanced"):
        """Load model from disk."""
        model_path = Path(model_dir) / f"advanced_xgboost_tf_{timeframe}.pkl"
        if not model_path.exists():
            raise FileNotFoundError(f"Advanced model not found: {model_path}")
        return joblib.load(model_path)


class AdvancedEnsembleWeightManager:
    """
    Manages adaptive weighting for Advanced multi-timeframe ensemble.
    
    Inherits the same logic as KDJEnsembleWeightManager but can be extended
    for advanced feature-specific weighting strategies.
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
                    'recent_accuracy': np.mean(self.performance_history[tf][-10:]),
                    'total_predictions': len(self.performance_history[tf])
                }
            else:
                summary[tf] = {
                    'accuracy': 0.0,
                    'recent_accuracy': 0.0,
                    'total_predictions': 0
                }
        return summary


class MultiTimeframeAdvancedEnsemble:
    """
    Multi-timeframe ensemble using ALL advanced directional features.
    
    This class mirrors the MultiTimeframeKDJEnsemble API for easy comparison
    but includes all advanced features, not just KDJ indicators.
    """

    def __init__(self, 
                 timeframes: List[int] = [5, 20, 50, 200],
                 model_dir: str = "models/mtfe_advanced"):
        """
        Initialize advanced multi-timeframe ensemble.
        
        Args:
            timeframes: List of timeframes to use
            model_dir: Directory to save/load models
        """
        self.timeframes = timeframes
        self.model_dir = model_dir
        self.models = {}
        self.weight_manager = AdvancedEnsembleWeightManager(timeframes)
        
        logger.info(f"Initialized Advanced Multi-Timeframe Ensemble with timeframes: {timeframes}")

    def train(self, data: pd.DataFrame, target_col: str = 'target'):
        """
        Train all timeframe models on the complete feature set.
        
        Args:
            data: DataFrame with ALL features (KDJ + Advanced)
            target_col: Name of target column
        """
        logger.info("Training Advanced multi-timeframe ensemble...")
        
        # Prepare features and target
        if target_col not in data.columns:
            raise ValueError(f"Target column '{target_col}' not found in data")
        
        # Remove non-feature columns for training
        feature_cols = [col for col in data.columns 
                       if col not in ['open', 'high', 'low', 'close', 'volume', 'timestamp', target_col]]
        
        X = data[feature_cols]
        y = data[target_col]
        
        logger.info(f"Training on {len(feature_cols)} features")
        logger.info(f"Feature categories: {self._analyze_feature_categories(feature_cols)}")
        
        # Train each timeframe model
        for timeframe in self.timeframes:
            logger.info(f"Training Advanced model for timeframe {timeframe}...")
            
            model = AdvancedTimeframeSpecificModel(timeframe, self.model_dir)
            model.train(X, y)
            model.save()
            
            self.models[timeframe] = model
        
        logger.info("All Advanced timeframe models trained successfully")

    def _analyze_feature_categories(self, feature_cols: List[str]) -> Dict[str, int]:
        """Analyze feature categories for logging."""
        categories = {
            'kdj': 0,
            'volume': 0,
            'divergence': 0,
            'pattern': 0,
            'regime': 0,
            'macd': 0,
            'bollinger': 0,
            'momentum': 0,
            'other': 0
        }
        
        for col in feature_cols:
            col_lower = col.lower()
            if 'kdj' in col_lower:
                categories['kdj'] += 1
            elif 'volume' in col_lower:
                categories['volume'] += 1
            elif 'divergence' in col_lower:
                categories['divergence'] += 1
            elif any(p in col_lower for p in ['engulfing', 'higher', 'lower']):
                categories['pattern'] += 1
            elif 'regime' in col_lower:
                categories['regime'] += 1
            elif 'macd' in col_lower:
                categories['macd'] += 1
            elif 'bb' in col_lower or 'bollinger' in col_lower:
                categories['bollinger'] += 1
            elif 'momentum' in col_lower:
                categories['momentum'] += 1
            else:
                categories['other'] += 1
        
        return categories

    def predict(self, 
                data: pd.DataFrame, 
                regime: str = 'MEDIUM',
                method: str = 'optimal',
                return_details: bool = False) -> Dict:
        """
        Make ensemble prediction using all advanced features.
        
        Args:
            data: DataFrame with features
            regime: Volatility regime ('LOW', 'MEDIUM', 'HIGH')
            method: Weighting method ('optimal', 'static', 'performance', 'regime', 'adaptive')
            return_details: Whether to return individual predictions
            
        Returns:
            Dictionary with ensemble prediction and optional details
        """
        if not self.models:
            raise ValueError("No models trained. Call train() first.")
        
        # Prepare features
        feature_cols = [col for col in data.columns 
                       if col not in ['open', 'high', 'low', 'close', 'volume', 'timestamp', 'target']]
        
        X = data[feature_cols]
        
        # Get individual predictions
        individual_predictions = {}
        for timeframe, model in self.models.items():
            try:
                pred = model.predict(X)
                individual_predictions[timeframe] = pred[-1] if len(pred) > 0 else 0.0
            except Exception as e:
                logger.warning(f"Error predicting with TF {timeframe}: {e}")
                individual_predictions[timeframe] = 0.0
        
        # Calculate weights
        weights = self.weight_manager.calculate_weights(regime, method)
        
        # Weighted ensemble prediction
        ensemble_prediction = sum(
            individual_predictions[tf] * weights.get(tf, 0.0) 
            for tf in self.timeframes
        )
        
        result = {
            'ensemble_prediction': ensemble_prediction,
            'weights': weights,
            'regime': regime,
            'method': method
        }
        
        if return_details:
            result['individual_predictions'] = individual_predictions
            result['feature_count'] = len(feature_cols)
        
        return result

    def save(self):
        """Save ensemble configuration."""
        config = {
            'timeframes': self.timeframes,
            'model_dir': self.model_dir,
            'weight_manager': self.weight_manager
        }
        
        config_path = Path(self.model_dir) / "ensemble_config.pkl"
        joblib.dump(config, config_path)
        logger.info(f"Saved Advanced ensemble config to {config_path}")

    def load(self):
        """Load ensemble configuration and models."""
        config_path = Path(self.model_dir) / "ensemble_config.pkl"
        if not config_path.exists():
            raise FileNotFoundError(f"Ensemble config not found: {config_path}")
        
        config = joblib.load(config_path)
        self.timeframes = config['timeframes']
        self.model_dir = config['model_dir']
        self.weight_manager = config['weight_manager']
        
        # Load individual models
        self.models = {}
        for timeframe in self.timeframes:
            try:
                self.models[timeframe] = AdvancedTimeframeSpecificModel.load(
                    timeframe, self.model_dir
                )
            except FileNotFoundError:
                logger.warning(f"Model for timeframe {timeframe} not found")
        
        logger.info(f"Loaded Advanced ensemble with {len(self.models)} models")

    def get_feature_importance(self, timeframe: int) -> Optional[Dict]:
        """Get feature importance for a specific timeframe model."""
        if timeframe not in self.models:
            return None
        
        model = self.models[timeframe]
        if model.model is None:
            return None
        
        try:
            importance = model.model.feature_importances_
            features = model.feature_columns
            
            return dict(zip(features, importance))
        except Exception as e:
            logger.warning(f"Error getting feature importance for TF {timeframe}: {e}")
            return None

    def get_ensemble_summary(self) -> Dict:
        """Get comprehensive ensemble summary."""
        summary = {
            'timeframes': self.timeframes,
            'model_count': len(self.models),
            'weight_manager_performance': self.weight_manager.get_performance_summary(),
            'feature_counts': {}
        }
        
        # Get feature counts for each model
        for timeframe, model in self.models.items():
            if model.feature_columns:
                summary['feature_counts'][timeframe] = len(model.feature_columns)
        
        return summary


# Convenience functions for easy import
def create_advanced_ensemble(timeframes: List[int] = [5, 20, 50, 200]) -> MultiTimeframeAdvancedEnsemble:
    """Create a new advanced ensemble."""
    return MultiTimeframeAdvancedEnsemble(timeframes)


if __name__ == "__main__":
    # Test the advanced ensemble
    print("Advanced Multi-Timeframe Ensemble")
    print("=" * 50)
    
    # Create sample data
    np.random.seed(42)
    n_samples = 1000
    
    data = pd.DataFrame({
        'open': np.random.randn(n_samples).cumsum() + 100,
        'high': np.random.randn(n_samples).cumsum() + 102,
        'low': np.random.randn(n_samples).cumsum() + 98,
        'close': np.random.randn(n_samples).cumsum() + 100,
        'volume': np.random.randint(1000, 10000, n_samples)
    })
    
    # Add some basic features
    data['close_ma_5'] = data['close'].rolling(5).mean()
    data['close_ma_20'] = data['close'].rolling(20).mean()
    data['volume_ma_5'] = data['volume'].rolling(5).mean()
    data['target'] = data['close'].pct_change().shift(-1)
    
    # Add some advanced features
    data['volume_surge'] = (data['volume'] > data['volume_ma_5'] * 1.5).astype(int)
    data['bullish_engulfing'] = np.random.randint(0, 2, n_samples)
    data['rsi_divergence'] = np.random.randn(n_samples)
    
    data = data.dropna()
    
    print(f"Sample data shape: {data.shape}")
    print(f"Features: {[col for col in data.columns if col not in ['open', 'high', 'low', 'close', 'volume', 'target']]}")
    
    # Create and train ensemble
    ensemble = create_advanced_ensemble()
    ensemble.train(data)
    
    # Test prediction
    test_data = data.tail(10)
    result = ensemble.predict(test_data, return_details=True)
    
    print(f"\nEnsemble prediction: {result['ensemble_prediction']:.6f}")
    print(f"Weights: {result['weights']}")
    print(f"Individual predictions: {result['individual_predictions']}")
    
    # Get summary
    summary = ensemble.get_ensemble_summary()
    print(f"\nEnsemble summary: {summary}")
