#!/usr/bin/env python3
"""
Advanced XGBoost Directional Tuning with Enhanced Features

This script trains XGBoost models with advanced directional features including:
- Multi-timeframe KDJ consensus
- Price action patterns (engulfing, higher highs/lows)
- Volume confirmation signals
- Momentum divergence detection
- Regime transition signals
"""

import argparse
import logging
import numpy as np
import pandas as pd
import xgboost as xgb
from pathlib import Path
from sklearn.model_selection import TimeSeriesSplit, GridSearchCV
from sklearn.metrics import mean_absolute_error, mean_squared_error, make_scorer
from typing import Tuple
import joblib
import sys

# Add the main production system to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'main_production_system'))

from core.advanced_directional_features import AdvancedDirectionalFeatures

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def directional_loss(y_pred, y_true):
    """Penalize incorrect direction more than magnitude error."""
    # Convert to numpy arrays if needed
    y_pred = np.array(y_pred)
    y_true = np.array(y_true)

    # Calculate direction changes
    pred_direction = np.sign(np.diff(y_pred))
    true_direction = np.sign(np.diff(y_true))

    # Direction penalty: 5x penalty for wrong direction
    direction_match = (pred_direction == true_direction)
    penalty = np.where(direction_match, 1.0, 5.0)

    # Apply penalty to squared errors
    errors = y_pred[1:] - y_true[1:]  # Skip first element due to diff
    weighted_errors = penalty * (errors ** 2)

    return np.mean(weighted_errors)


def directional_accuracy_scorer(y_true, y_pred):
    """Scorer for directional accuracy (higher is better)."""
    y_pred = np.array(y_pred)
    y_true = np.array(y_true)

    if len(y_pred) < 2 or len(y_true) < 2:
        return 0.0

    pred_direction = np.sign(np.diff(y_pred))
    true_direction = np.sign(np.diff(y_true))

    correct = np.sum(pred_direction == true_direction)
    total = len(pred_direction)

    return (correct / total) * 100 if total > 0 else 0.0


def create_engineered_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create basic engineered features."""
    # Basic technical indicators
    df['close_lag_1'] = df['close'].shift(1)
    df['close_lag_2'] = df['close'].shift(2)
    df['close_lag_5'] = df['close'].shift(5)
    df['close_lag_10'] = df['close'].shift(10)
    
    # Returns
    df['close_return_1'] = df['close'].pct_change(1)
    df['close_return_5'] = df['close'].pct_change(5)
    df['close_return_10'] = df['close'].pct_change(10)
    
    # Moving averages
    df['close_ma_5'] = df['close'].rolling(5).mean()
    df['close_ma_10'] = df['close'].rolling(10).mean()
    df['close_ma_20'] = df['close'].rolling(20).mean()
    
    # Standard deviations
    df['close_std_5'] = df['close'].rolling(5).std()
    df['close_std_10'] = df['close'].rolling(10).std()
    df['close_std_20'] = df['close'].rolling(20).std()
    
    # Volume moving averages
    if 'volume' in df.columns:
        df['volume_ma_5'] = df['volume'].rolling(5).mean()
        df['volume_ma_10'] = df['volume'].rolling(10).mean()
        df['volume_ma_20'] = df['volume'].rolling(20).mean()
    else:
        # Create dummy volume columns if not present
        df['volume'] = 1000000
        df['volume_ma_5'] = df['volume'].rolling(5).mean()
        df['volume_ma_10'] = df['volume'].rolling(10).mean()
        df['volume_ma_20'] = df['volume'].rolling(20).mean()
    
    # RSI
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['close_rsi_14'] = 100 - (100 / (1 + rs))
    
    # KDJ
    low_min = df['low'].rolling(window=9).min()
    high_max = df['high'].rolling(window=9).max()
    rsv = (df['close'] - low_min) / (high_max - low_min) * 100
    df['close_kdj_k'] = rsv.ewm(com=2).mean()
    df['close_kdj_d'] = df['close_kdj_k'].ewm(com=2).mean()
    df['close_kdj_j'] = 3 * df['close_kdj_k'] - 2 * df['close_kdj_d']
    
    # MACD
    exp1 = df['close'].ewm(span=12).mean()
    exp2 = df['close'].ewm(span=26).mean()
    df['close_macd'] = exp1 - exp2
    df['close_macd_signal'] = df['close_macd'].ewm(span=9).mean()
    
    # Bollinger Bands
    bb_middle = df['close'].rolling(20).mean()
    bb_std = df['close'].rolling(20).std()
    df['close_bollinger_upper'] = bb_middle + (bb_std * 2)
    df['close_bollinger_lower'] = bb_middle - (bb_std * 2)
    
    return df


def prepare_data(data_file: str, target_col: str = 'target') -> Tuple[pd.DataFrame, pd.Series]:
    """Prepare data with advanced features."""
    logger.info(f"Loading data from {data_file}")
    df = pd.read_csv(data_file)
    
    # Standardize timestamp
    if 'timestamp' in df.columns:
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.sort_values('timestamp').reset_index(drop=True)
    
    # Create basic engineered features
    df = create_engineered_features(df)
    
    # Create advanced directional features
    logger.info("Creating advanced directional features...")
    advanced_features = AdvancedDirectionalFeatures()
    advanced_df = advanced_features.create_advanced_directional_features(df)
    
    # Combine with original features
    feature_cols = [col for col in df.columns if col not in ['timestamp', target_col, 'time', 'volatility_regime']]
    combined_features = pd.concat([df[feature_cols], advanced_df], axis=1)
    
    # Remove columns that are all NaN or mostly NaN
    nan_threshold = 0.5
    nan_ratio = combined_features.isnull().sum() / len(combined_features)
    columns_to_drop = nan_ratio[nan_ratio > nan_threshold].index
    combined_features = combined_features.drop(columns=columns_to_drop)
    
    # Convert object columns to numeric or drop them
    for col in combined_features.columns:
        if combined_features[col].dtype == 'object':
            try:
                combined_features[col] = pd.to_numeric(combined_features[col], errors='coerce')
            except:
                combined_features = combined_features.drop(columns=[col])
    
    # Fill NaN values
    combined_features = combined_features.ffill().bfill()
    combined_features = combined_features.dropna()
    
    # Ensure all columns are numeric
    combined_features = combined_features.select_dtypes(include=[np.number])
    
    # Prepare target
    target = df[target_col].loc[combined_features.index]
    
    logger.info(f"Final feature matrix shape: {combined_features.shape}")
    logger.info(f"Target series length: {len(target)}")
    
    return combined_features, target


def coarse_grid_search(X: pd.DataFrame, y: pd.Series, n_splits: int = 5) -> dict:
    """Perform coarse grid search for hyperparameter tuning."""
    logger.info("Starting coarse grid search...")
    
    # Coarse parameter grid
    param_grid = {
        'max_depth': [6, 8, 10, 12],
        'learning_rate': [0.05, 0.1, 0.15, 0.2],
        'n_estimators': [100, 200, 300],
        'min_child_weight': [1, 3, 5],
        'reg_alpha': [0, 0.1, 0.5],
        'reg_lambda': [1, 1.5, 2]
    }
    
    # Time series split
    tscv = TimeSeriesSplit(n_splits=n_splits)
    
    # Create scorer for directional accuracy
    directional_scorer = make_scorer(directional_accuracy_scorer, greater_is_better=True)
    
    # XGBoost model
    model = xgb.XGBRegressor(
        objective='reg:squarederror',
        random_state=42,
        n_jobs=-1
    )
    
    # Grid search
    grid_search = GridSearchCV(
        model,
        param_grid,
        cv=tscv,
        scoring=directional_scorer,
        n_jobs=-1,
        verbose=1
    )
    
    grid_search.fit(X, y)
    
    logger.info(f"Best parameters (coarse): {grid_search.best_params_}")
    logger.info(f"Best score (coarse): {grid_search.best_score_:.2f}%")
    
    return grid_search.best_params_


def fine_grid_search(X: pd.DataFrame, y: pd.Series, best_params: dict, n_splits: int = 5) -> dict:
    """Perform fine grid search around best parameters."""
    logger.info("Starting fine grid search...")
    
    # Fine parameter grid around best parameters
    param_grid = {
        'max_depth': [best_params['max_depth'] - 1, best_params['max_depth'], best_params['max_depth'] + 1],
        'learning_rate': [
            best_params['learning_rate'] - 0.02,
            best_params['learning_rate'],
            best_params['learning_rate'] + 0.02
        ],
        'n_estimators': [best_params['n_estimators'] - 50, best_params['n_estimators'], best_params['n_estimators'] + 50],
        'min_child_weight': [best_params['min_child_weight'] - 1, best_params['min_child_weight'], best_params['min_child_weight'] + 1],
        'reg_alpha': [best_params['reg_alpha'] - 0.05, best_params['reg_alpha'], best_params['reg_alpha'] + 0.05],
        'reg_lambda': [best_params['reg_lambda'] - 0.2, best_params['reg_lambda'], best_params['reg_lambda'] + 0.2]
    }
    
    # Ensure all values are positive
    for param, values in param_grid.items():
        param_grid[param] = [max(0.01, v) for v in values if v > 0]
    
    # Time series split
    tscv = TimeSeriesSplit(n_splits=n_splits)
    
    # Create scorer for directional accuracy
    directional_scorer = make_scorer(directional_accuracy_scorer, greater_is_better=True)
    
    # XGBoost model
    model = xgb.XGBRegressor(
        objective='reg:squarederror',
        random_state=42,
        n_jobs=-1
    )
    
    # Grid search
    grid_search = GridSearchCV(
        model,
        param_grid,
        cv=tscv,
        scoring=directional_scorer,
        n_jobs=-1,
        verbose=1
    )
    
    grid_search.fit(X, y)
    
    logger.info(f"Best parameters (fine): {grid_search.best_params_}")
    logger.info(f"Best score (fine): {grid_search.best_score_:.2f}%")
    
    return grid_search.best_params_


def evaluate_model(model: xgb.XGBRegressor, X: pd.DataFrame, y: pd.Series) -> dict:
    """Evaluate model performance."""
    predictions = model.predict(X)
    
    # Calculate metrics
    mae = mean_absolute_error(y, predictions)
    rmse = np.sqrt(mean_squared_error(y, predictions))
    directional_acc = directional_accuracy_scorer(y, predictions)
    
    # Calculate feature importance
    feature_importance = model.feature_importances_
    feature_names = X.columns
    
    # Get top 10 most important features
    importance_df = pd.DataFrame({
        'feature': feature_names,
        'importance': feature_importance
    }).sort_values('importance', ascending=False)
    
    top_features = importance_df.head(10)
    
    return {
        'mae': mae,
        'rmse': rmse,
        'directional_accuracy': directional_acc,
        'top_features': top_features
    }


def main():
    """Main training function."""
    parser = argparse.ArgumentParser(description='Advanced XGBoost Directional Tuning')
    parser.add_argument('--data', required=True, help='Path to CSV data file')
    parser.add_argument('--target-col', default='target', help='Target column name')
    parser.add_argument('--timestamp-col', default='timestamp', help='Timestamp column name')
    parser.add_argument('--n-splits', type=int, default=5, help='Number of CV splits')
    parser.add_argument('--test-fraction', type=float, default=0.2, help='Test set fraction')
    parser.add_argument('--model-output', default='xgboost_advanced_directional_model.pkl', help='Output model file')
    parser.add_argument('--use-directional-loss', action='store_true', help='Use directional loss function')
    
    args = parser.parse_args()
    
    logger.info("Starting Advanced XGBoost Directional Tuning")
    logger.info(f"Data file: {args.data}")
    logger.info(f"Target column: {args.target_col}")
    logger.info(f"Use directional loss: {args.use_directional_loss}")
    
    # Prepare data
    X, y = prepare_data(args.data, args.target_col)
    
    # Split data
    split_idx = int(len(X) * (1 - args.test_fraction))
    X_train, X_test = X[:split_idx], X[split_idx:]
    y_train, y_test = y[:split_idx], y[split_idx:]
    
    logger.info(f"Training set size: {len(X_train)}")
    logger.info(f"Test set size: {len(X_test)}")
    
    # Coarse grid search
    best_params = coarse_grid_search(X_train, y_train, args.n_splits)
    
    # Fine grid search
    final_params = fine_grid_search(X_train, y_train, best_params, args.n_splits)
    
    # Train final model
    logger.info("Training final model with best parameters...")
    final_model = xgb.XGBRegressor(
        objective='reg:squarederror',
        random_state=42,
        n_jobs=-1,
        **final_params
    )
    
    final_model.fit(X_train, y_train)
    
    # Evaluate on test set
    logger.info("Evaluating final model...")
    test_metrics = evaluate_model(final_model, X_test, y_test)
    
    logger.info("="*60)
    logger.info("FINAL MODEL PERFORMANCE")
    logger.info("="*60)
    logger.info(f"Test MAE: {test_metrics['mae']:.4f}")
    logger.info(f"Test RMSE: {test_metrics['rmse']:.4f}")
    logger.info(f"Test Directional Accuracy: {test_metrics['directional_accuracy']:.2f}%")
    
    logger.info("\nTop 10 Most Important Features:")
    for _, row in test_metrics['top_features'].iterrows():
        logger.info(f"  {row['feature']}: {row['importance']:.4f}")
    
    # Save model
    model_path = Path(args.model_output)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(final_model, model_path)
    logger.info(f"Model saved to: {model_path}")
    
    # Save feature names for later use
    feature_names_path = model_path.with_suffix('.features.txt')
    with open(feature_names_path, 'w') as f:
        for feature in X.columns:
            f.write(f"{feature}\n")
    logger.info(f"Feature names saved to: {feature_names_path}")
    
    logger.info("Advanced XGBoost Directional Tuning Complete!")


if __name__ == "__main__":
    main()
