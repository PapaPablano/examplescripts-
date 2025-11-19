#!/usr/bin/env python3
"""
Custom Trading Ensemble - Your Multi-Timeframe Strategy

Uses your custom features with hierarchical weighting:
- Context (20%): Daily/Weekly - "The current"
- Decision (50%): 4-hour - "Clearest vision"
- Preview (30%): 1hr/10min - "What's coming"

Author: Your Trading Edge Ensemble
Date: October 27, 2025
"""

import pandas as pd
import numpy as np
from typing import Dict, Optional
import xgboost as xgb
from sklearn.model_selection import train_test_split
import logging

from custom_trading_features import CustomTradingFeatures

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class CustomTradingEnsemble:
    """
    Multi-timeframe ensemble using YOUR exact trading strategy.

    Feature weights match your decision hierarchy:
    - 4hr indicators: 50% (primary decision)
    - Preview (1hr/10min): 30% (early warning)
    - Context (daily/weekly): 20% (direction/wave size)
    """

    def __init__(self, xgb_params: Optional[Dict] = None):
        """
        Initialize custom ensemble.

        Args:
            xgb_params: Optional XGBoost parameters
        """
        self.feature_generator = CustomTradingFeatures()
        self.model = None
        self.feature_names = None
        self.feature_weights = self._define_feature_weights()

        # XGBoost parameters
        self.xgb_params = xgb_params or {
            'objective': 'binary:logistic',
            'eval_metric': 'logloss',
            'max_depth': 5,
            'learning_rate': 0.05,
            'n_estimators': 200,
            'subsample': 0.8,
            'colsample_bytree': 0.8,
            'random_state': 42
        }

    def _define_feature_weights(self) -> Dict[str, float]:
        """
        Define feature importance weights based on your strategy.

        Your hierarchy:
        - 4hr (Decision): 50%
        - Preview: 30%
        - Context: 20%
        """
        weights = {}

        # Context features (20% total)
        context_features = [
            'daily_kdj_j_d_distance', 'weekly_kdj_j_d_distance',
            'daily_kdj_j_moving_to_d', 'daily_supertrend_bullish',
            'daily_supertrend_strength', 'weekly_supertrend_bullish',
            'context_alignment', 'expected_wave_size'
        ]
        for feat in context_features:
            weights[feat] = 0.20 / len(context_features)

        # Decision features (50% total) - Your primary signals
        decision_core = [
            '4hr_supertrend_bullish',  # Your #1 signal
            '4hr_kdj_j_d_distance',    # Your forecast
            '4hr_price_above_supertrend'  # Your support test
        ]
        for feat in decision_core:
            weights[feat] = 0.20 / len(decision_core)  # 20% to core signals

        decision_secondary = [
            '4hr_supertrend_strength', '4hr_kdj_j_d_cross_up',
            '4hr_kdj_j_d_cross_down', '4hr_supertrend_support_test',
            '4hr_supertrend_value_declining', '4hr_macd_d_bearish',
            '4hr_kdj_macd_agreement'
        ]
        for feat in decision_secondary:
            weights[feat] = 0.15 / len(decision_secondary)  # 15% to secondary

        decision_bb = [
            '4hr_bollinger_position', '4hr_bollinger_width',
            '4hr_bollinger_narrowing', '4hr_bollinger_riding_upper',
            '4hr_bollinger_riding_lower', '4hr_bollinger_rejection'
        ]
        for feat in decision_bb:
            weights[feat] = 0.15 / len(decision_bb)  # 15% to Bollinger

        # Preview features (30% total) - Your cascade theory
        preview_features = [
            '1hr_kdj_j_d_distance', '1hr_supertrend_bullish',
            '10min_kdj_j_d_distance', '10min_supertrend_bullish',
            'preview_alignment', 'preview_momentum_building',
            'preview_momentum_weakening', '10min_kdj_j_d_cross_up',
            '10min_kdj_j_d_cross_down'
        ]
        for feat in preview_features:
            weights[feat] = 0.30 / len(preview_features)

        # Composite features (bonus weight)
        composite_features = [
            'high_confidence_long', 'exit_signal_forming',
            'support_held', 'trend_change_imminent',
            'wave_cascade_aligned'
        ]
        for feat in composite_features:
            weights[feat] = 0.10 / len(composite_features)  # Extra 10% bonus

        return weights

    def apply_feature_weights(self, features: pd.DataFrame) -> pd.DataFrame:
        """
        Apply your custom feature weights.

        Multiplies each feature by its importance weight.
        """
        weighted_features = features.copy()

        for col in weighted_features.columns:
            if col in self.feature_weights:
                weight = self.feature_weights[col]
                weighted_features[col] = weighted_features[col] * weight

        return weighted_features

    def train(self, df_10min: pd.DataFrame,
             df_1hr: pd.DataFrame,
             df_4hr: pd.DataFrame,
             df_daily: pd.DataFrame,
             df_weekly: pd.DataFrame,
             target_col: str = 'target'):
        """
        Train ensemble on your multi-timeframe data.

        Args:
            df_10min, df_1hr, df_4hr, df_daily, df_weekly: OHLCV DataFrames
            target_col: Target variable column name
        """
        logger.info("Generating custom features...")

        # Generate features
        features = self.feature_generator.create_all_features(
            df_10min, df_1hr, df_4hr, df_daily, df_weekly
        )

        self.feature_names = features.columns.tolist()

        # Apply your custom weights
        logger.info("Applying custom feature weights...")
        features_weighted = self.apply_feature_weights(features)

        # Align target with features
        if target_col in df_4hr.columns:
            target = df_4hr[target_col].reindex(features.index)
        else:
            # Create target: next 4hr return direction
            returns = df_4hr['close'].pct_change().shift(-1)
            target = (returns > 0).astype(int)
            target = target.reindex(features.index)

        # Drop NaN
        valid_idx = ~(features_weighted.isna().any(axis=1) | target.isna())
        X = features_weighted[valid_idx]
        y = target[valid_idx]

        logger.info(f"Training samples: {len(X)}")
        logger.info(f"Positive samples: {y.sum()} ({y.mean()*100:.1f}%)")

        # Train XGBoost
        logger.info("Training XGBoost model...")
        self.model = xgb.XGBClassifier(**self.xgb_params)
        self.model.fit(X, y)

        logger.info("✅ Training complete!")

        # Feature importance
        importance = pd.DataFrame({
            'feature': self.feature_names,
            'importance': self.model.feature_importances_
        }).sort_values('importance', ascending=False)

        logger.info("\nTop 10 Most Important Features:")
        print(importance.head(10).to_string(index=False))

        return self

    def predict(self, df_10min: pd.DataFrame,
               df_1hr: pd.DataFrame,
               df_4hr: pd.DataFrame,
               df_daily: pd.DataFrame,
               df_weekly: pd.DataFrame) -> pd.DataFrame:
        """
        Generate predictions using your custom strategy.

        Returns:
            DataFrame with predictions and probabilities
        """
        if self.model is None:
            raise ValueError("Model not trained. Call train() first.")

        # Generate features
        features = self.feature_generator.create_all_features(
            df_10min, df_1hr, df_4hr, df_daily, df_weekly
        )

        # Apply weights
        features_weighted = self.apply_feature_weights(features)

        # Drop NaN
        valid_idx = ~features_weighted.isna().any(axis=1)
        X = features_weighted[valid_idx]

        # Predict
        predictions = self.model.predict(X)
        probabilities = self.model.predict_proba(X)[:, 1]

        # Create results DataFrame
        results = pd.DataFrame({
            'prediction': predictions,
            'probability': probabilities,
            'confidence': np.abs(probabilities - 0.5) * 2  # 0 to 1 scale
        }, index=X.index)

        return results

    def evaluate(self, df_10min: pd.DataFrame,
                df_1hr: pd.DataFrame,
                df_4hr: pd.DataFrame,
                df_daily: pd.DataFrame,
                df_weekly: pd.DataFrame,
                target_col: str = 'target') -> Dict:
        """
        Evaluate model performance.

        Returns:
            Dictionary with accuracy metrics
        """
        # Generate features
        features = self.feature_generator.create_all_features(
            df_10min, df_1hr, df_4hr, df_daily, df_weekly
        )

        features_weighted = self.apply_feature_weights(features)

        # Get target
        if target_col in df_4hr.columns:
            target = df_4hr[target_col].reindex(features.index)
        else:
            returns = df_4hr['close'].pct_change().shift(-1)
            target = (returns > 0).astype(int)
            target = target.reindex(features.index)

        # Valid data
        valid_idx = ~(features_weighted.isna().any(axis=1) | target.isna())
        X = features_weighted[valid_idx]
        y = target[valid_idx]

        # Predictions
        y_pred = self.model.predict(X)
        y_prob = self.model.predict_proba(X)[:, 1]

        # Metrics
        accuracy = (y_pred == y).mean()

        # By confidence level
        high_conf = y_prob > 0.6
        if high_conf.sum() > 0:
            high_conf_acc = (y_pred[high_conf] == y[high_conf]).mean()
        else:
            high_conf_acc = 0

        results = {
            'accuracy': accuracy,
            'high_confidence_accuracy': high_conf_acc,
            'high_confidence_samples': high_conf.sum(),
            'total_samples': len(y)
        }

        return results


if __name__ == "__main__":
    print("Custom Trading Ensemble - Ready to use!")
    print("\nYour feature hierarchy:")
    print("  - Context (20%): Daily/Weekly - 'The current'")
    print("  - Decision (50%): 4-hour - 'Clearest vision'")
    print("  - Preview (30%): 1hr/10min - 'What's coming'")
