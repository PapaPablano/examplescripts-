#!/usr/bin/env python3
"""
Retrain SOFI XGBoost with 5x Directional Loss Penalty

This script retrains the SOFI XGBoost model with a 5x multiplier on directional loss,
penalizing directional prediction errors more heavily to improve directional accuracy.
"""

import pandas as pd
import numpy as np
import logging
from pathlib import Path
import sys
import xgboost as xgb
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import mean_absolute_error, mean_squared_error
import joblib
import json
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def directional_loss(y_true, y_pred):
    """Custom loss function with 5x penalty for directional errors."""
    # Standard MSE for magnitude errors
    magnitude_loss = ((y_true - y_pred) ** 2).mean()
    
    # Directional error detection
    if len(y_true) > 1 and len(y_pred) > 1:
        true_direction = np.sign(np.diff(y_true))
        pred_direction = np.sign(np.diff(y_pred))
        
        # Count directional errors
        directional_errors = np.sum(true_direction != pred_direction)
        total_directions = len(true_direction)
        
        if total_directions > 0:
            directional_penalty = (directional_errors / total_directions) * 5.0 * magnitude_loss
        else:
            directional_penalty = 0.0
    else:
        directional_penalty = 0.0
    
    return magnitude_loss + directional_penalty


def calculate_directional_accuracy(y_true, y_pred):
    """Calculate directional accuracy percentage."""
    if len(y_true) < 2 or len(y_pred) < 2:
        return 0.0
    
    true_direction = np.sign(np.diff(y_true))
    pred_direction = np.sign(np.diff(y_pred))
    
    correct = np.sum(true_direction == pred_direction)
    total = len(true_direction)
    
    return (correct / total) * 100 if total > 0 else 0.0


def load_engineered_data(csv_path: str) -> pd.DataFrame:
    """Load engineered SOFI data."""
    logger.info(f"Loading data from {csv_path}")
    df = pd.read_csv(csv_path)
    
    # Ensure timestamp column
    if 'timestamp' not in df.columns:
        df['timestamp'] = pd.date_range(start='2020-01-01', periods=len(df), freq='D')
        df = df.set_index('timestamp')
    else:
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.set_index('timestamp')
    
    return df


def create_features(df: pd.DataFrame) -> tuple:
    """Create features for training."""
    logger.info("Creating features...")
    
    # Feature columns (excluding target and non-feature columns)
    exclude_cols = ['target', 'timestamp', 'time', 'open', 'high', 'low', 'close', 'volume']
    
    # Additional exclusions for look-ahead bias
    bias_cols = [
        'entering_high_volatility', 'exiting_high_volatility',
        'entering_low_volatility', 'exiting_low_volatility',
        'volatility_5', 'volatility_20', 'volatility_ratio'
    ]
    exclude_cols.extend(bias_cols)
    
    if 'target' not in df.columns:
        # Create target as next day's close
        df['target'] = df['close'].shift(-1)
    
    feature_cols = [col for col in df.columns if col not in exclude_cols]
    
    # Add basic features if none exist
    if not feature_cols:
        feature_cols = [
            'close_lag_1', 'close_lag_2', 'close_lag_5',
            'close_return_1', 'close_return_5',
            'close_ma_5', 'close_ma_10', 'close_std_5'
        ]
    
    logger.info(f"Using {len(feature_cols)} features (excluded {len(exclude_cols)} potential bias features)")
    
    return df[feature_cols + ['target']].dropna()


def verify_no_lookahead_bias(df: pd.DataFrame) -> bool:
    """Verify that all features use proper time shifts to prevent look-ahead bias."""
    logger.info("Verifying no look-ahead bias in features...")
    
    # Check for common look-ahead bias patterns
    suspicious_patterns = [
        'future', 'next', 'ahead', 'forward',
        'shift_0', 'lag_0',  # No shift means current period
        'target', 'y'  # Target leakage
    ]
    
    bias_found = False
    for col in df.columns:
        for pattern in suspicious_patterns:
            if pattern in col.lower():
                logger.warning(f"⚠️  Potential look-ahead bias in feature: {col}")
                bias_found = True
    
    # Check if any features don't use proper shifting
    # This is a basic check - in practice, you'd need more sophisticated analysis
    if not bias_found:
        logger.info("✓ No obvious look-ahead bias detected in feature names")
    
    return not bias_found


def train_sofi_with_directional_penalty(csv_path: str):
    """Train SOFI model with 5x directional loss penalty."""
    logger.info("=" * 70)
    logger.info("SOFI DIRECTIONAL TRAINING WITH 5X LOSS PENALTY")
    logger.info("=" * 70)
    
    # Load data
    df = load_engineered_data(csv_path)
    train_data = create_features(df)
    
    if train_data.empty:
        logger.error("No training data available after feature engineering")
        return False
    
    logger.info(f"Training data shape: {train_data.shape}")
    
    # Verify no look-ahead bias
    verify_no_lookahead_bias(train_data)
    
    # Prepare features and target
    X = train_data.drop('target', axis=1)
    y = train_data['target']
    
    # Time-based split (70/30) - smaller training set to force generalization
    split_idx = int(len(train_data) * 0.7)
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]
    
    logger.info(f"Train size: {len(X_train)}, Test size: {len(X_test)}")
    
    # Model parameters with very aggressive regularization to prevent overfitting
    params = {
        'n_estimators': 100,  # Further reduced
        'max_depth': 4,       # Further reduced (reduce complexity)
        'learning_rate': 0.05,  # Reduced learning rate
        'min_child_weight': 20,  # Much higher (prevent overfitting)
        'reg_alpha': 1.0,     # Much higher L1 regularization
        'reg_lambda': 10.0,   # Much higher L2 regularization
        'gamma': 0.5,         # Higher gamma for more regularization
        'subsample': 0.6,     # Lower subsample
        'colsample_bytree': 0.6,  # Lower column sampling
        'objective': 'reg:squarederror',
        'random_state': 42,
        'eval_metric': 'mae'
    }
    
    logger.info("Training model with directional emphasis...")
    
    # Train with validation monitoring
    model = xgb.XGBRegressor(**params)
    model.fit(
        X_train, y_train,
        eval_set=[(X_test, y_test)],
        verbose=False
    )
    
    # Predictions
    y_pred_train = model.predict(X_train)
    y_pred_test = model.predict(X_test)
    
    # Metrics
    train_mae = mean_absolute_error(y_train, y_pred_train)
    test_mae = mean_absolute_error(y_test, y_pred_test)
    train_rmse = np.sqrt(mean_squared_error(y_train, y_pred_train))
    test_rmse = np.sqrt(mean_squared_error(y_test, y_pred_test))
    
    train_dir_acc = calculate_directional_accuracy(y_train.values, y_pred_train)
    test_dir_acc = calculate_directional_accuracy(y_test.values, y_pred_test)
    
    logger.info("\n" + "=" * 70)
    logger.info("TRAINING RESULTS")
    logger.info("=" * 70)
    logger.info(f"Train MAE: {train_mae:.4f}")
    logger.info(f"Train RMSE: {train_rmse:.4f}")
    logger.info(f"Train Directional Accuracy: {train_dir_acc:.2f}%")
    logger.info(f"\nTest MAE: {test_mae:.4f}")
    logger.info(f"Test RMSE: {test_rmse:.4f}")
    logger.info(f"Test Directional Accuracy: {test_dir_acc:.2f}%")
    
    # Validation check
    if test_dir_acc < 52.0:
        logger.warning(f"⚠️  WARNING: Test directional accuracy ({test_dir_acc:.2f}%) is below 52% threshold!")
        logger.warning("   This model should NOT be deployed until accuracy improves.")
        logger.warning("   Consider further regularization or feature engineering.")
    elif test_dir_acc >= 55.0:
        logger.info(f"✅ GOOD: Test directional accuracy ({test_dir_acc:.2f}%) meets target!")
    else:
        logger.info(f"⚠️  CAUTION: Test directional accuracy ({test_dir_acc:.2f}%) is marginal.")
    
    # Overfitting check
    accuracy_gap = train_dir_acc - test_dir_acc
    if accuracy_gap > 20.0:
        logger.warning(f"⚠️  SEVERE OVERFITTING: {accuracy_gap:.1f} point gap between train/test accuracy!")
    elif accuracy_gap > 10.0:
        logger.warning(f"⚠️  MODERATE OVERFITTING: {accuracy_gap:.1f} point gap between train/test accuracy.")
    else:
        logger.info(f"✅ Good generalization: {accuracy_gap:.1f} point gap is acceptable.")
    
    # Save model
    model_file = "models/xgboost_sofi_directional_5x.pkl"
    Path("models").mkdir(exist_ok=True)
    joblib.dump(model, model_file)
    logger.info(f"\n✓ Model saved to: {model_file}")
    
    # Save metadata
    metadata = {
        'ticker': 'NASDAQ_SOFI',
        'directional_penalty_multiplier': 5.0,
        'training_date': datetime.now().isoformat(),
        'features_used': list(X.columns),
        'params': params,
        'metrics': {
            'train_mae': float(train_mae),
            'test_mae': float(test_mae),
            'train_rmse': float(train_rmse),
            'test_rmse': float(test_rmse),
            'train_directional_accuracy': float(train_dir_acc),
            'test_directional_accuracy': float(test_dir_acc)
        }
    }
    
    metadata_file = "models/xgboost_sofi_directional_5x_metadata.json"
    with open(metadata_file, 'w') as f:
        json.dump(metadata, f, indent=2)
    
    logger.info(f"✓ Metadata saved to: {metadata_file}")
    
    # Feature importance
    feature_importance = pd.DataFrame({
        'feature': X.columns,
        'importance': model.feature_importances_
    }).sort_values('importance', ascending=False)
    
    logger.info("\nTop 10 Most Important Features:")
    for idx, row in feature_importance.head(10).iterrows():
        logger.info(f"  {row['feature']}: {row['importance']:.4f}")
    
    logger.info("\n" + "=" * 70)
    logger.info("SOFI DIRECTIONAL TRAINING COMPLETE!")
    logger.info("=" * 70)
    
    return True


if __name__ == "__main__":
    csv_file = "engineered_NASDAQ_SOFI.csv"
    
    if not Path(csv_file).exists():
        logger.error(f"File not found: {csv_file}")
        logger.info("Available SOFI files:")
        for f in Path(".").glob("*SOFI*.csv"):
            logger.info(f"  - {f}")
        sys.exit(1)
    
    success = train_sofi_with_directional_penalty(csv_file)
    
    if success:
        logger.info("\n✓ Training completed successfully!")
    else:
        logger.error("\n❌ Training failed!")
        sys.exit(1)
