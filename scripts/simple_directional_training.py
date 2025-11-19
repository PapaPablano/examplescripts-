#!/usr/bin/env python3
"""
Simple Directional Training Script

This script processes walk-forward CSV files with basic features only,
avoiding the advanced directional features that cause DataFrame issues.
"""

import pandas as pd
import numpy as np
import logging
from pathlib import Path
import sys
import subprocess
import xgboost as xgb
from sklearn.model_selection import TimeSeriesSplit, GridSearchCV
from sklearn.metrics import mean_absolute_error, mean_squared_error, make_scorer
import joblib

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def directional_accuracy_scorer(y_true, y_pred):
    """Scorer for directional accuracy (higher is better)."""
    y_pred = np.asarray(y_pred)
    y_true = np.asarray(y_true)

    if len(y_pred) < 2 or len(y_true) < 2:
        return 0.0

    pred_direction = np.sign(np.diff(y_pred))
    true_direction = np.sign(np.diff(y_true))

    correct = np.sum(pred_direction == true_direction)
    total = len(pred_direction)

    return (correct / total) * 100 if total > 0 else 0.0


def create_basic_features(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Create basic engineered features for a given ticker's data."""
    logger.info(f"Creating basic features for {ticker}...")
    
    # Create a copy to avoid modifying original
    df = df.copy()
    
    # Convert time column to timestamp if it exists
    if 'time' in df.columns:
        df['timestamp'] = pd.to_datetime(df['time'], unit='s')
        df = df.set_index('timestamp')
    elif 'timestamp' not in df.columns:
        # Create a dummy timestamp if none exists
        df['timestamp'] = pd.date_range(start='2020-01-01', periods=len(df), freq='D')
        df = df.set_index('timestamp')
    
    # Ensure we have OHLC data
    required_cols = ['open', 'high', 'low', 'close']
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        logger.error(f"Missing required columns for {ticker}: {missing_cols}")
        return pd.DataFrame()
    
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
    if 'Volume' in df.columns:
        df['volume'] = df['Volume']
    elif 'volume' in df.columns:
        df['volume'] = df['volume']
    else:
        df['volume'] = 1000000  # Default volume
    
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
    
    # Target (next period close)
    df['target'] = df['close'].shift(-1)
    
    # Remove columns that are all NaN or mostly NaN
    nan_threshold = 0.5
    nan_ratio = df.isnull().sum() / len(df)
    columns_to_drop = nan_ratio[nan_ratio > nan_threshold].index
    df = df.drop(columns=columns_to_drop)
    
    # Convert object columns to numeric or drop them
    for col in df.columns:
        if df[col].dtype == 'object':
            try:
                df[col] = pd.to_numeric(df[col], errors='coerce')
            except:
                df = df.drop(columns=[col])
    
    # Fill NaN values
    df = df.ffill().bfill()
    df = df.dropna()
    
    # Ensure all columns are numeric
    df = df.select_dtypes(include=[np.number])
    
    # Reset index to have timestamp as a column
    df = df.reset_index()
    
    logger.info(f"✓ Created {len(df)} basic features for {ticker}")
    return df


def train_simple_model(ticker: str, csv_file: str) -> bool:
    """Train a simple XGBoost model for a single ticker."""
    logger.info(f"\n{'='*60}")
    logger.info(f"TRAINING SIMPLE MODEL: {ticker}")
    logger.info(f"{'='*60}")
    
    try:
        # Load data
        logger.info(f"Loading data from: {csv_file}")
        df = pd.read_csv(csv_file)
        logger.info(f"Loaded {len(df)} rows for {ticker}")
        
        # Create basic features
        engineered_df = create_basic_features(df, ticker)
        
        if engineered_df.empty:
            logger.error(f"No engineered features created for {ticker}")
            return False
        
        # Save engineered features
        engineered_file = f"simple_engineered_{ticker}.csv"
        engineered_df.to_csv(engineered_file, index=False)
        logger.info(f"✓ Saved engineered features to: {engineered_file}")
        
        # Prepare features and target
        feature_cols = [col for col in engineered_df.columns if col not in ['timestamp', 'target']]
        X = engineered_df[feature_cols]
        y = engineered_df['target']
        
        # Split data
        test_size = int(len(X) * 0.15)
        X_train, X_test = X.iloc[:-test_size], X.iloc[-test_size:]
        y_train, y_test = y.iloc[:-test_size], y.iloc[-test_size:]
        
        logger.info(f"Training set size: {len(X_train)}")
        logger.info(f"Test set size: {len(X_test)}")
        
        # Simple grid search with fewer parameters
        param_grid = {
            'n_estimators': [100, 200],
            'max_depth': [6, 9],
            'learning_rate': [0.1, 0.15],
            'min_child_weight': [1, 5],
            'reg_alpha': [0, 0.1],
            'reg_lambda': [1, 1.5]
        }
        
        model = xgb.XGBRegressor(objective='reg:squarederror', eval_metric='mae', random_state=42)
        tscv = TimeSeriesSplit(n_splits=3)
        scorer = make_scorer(directional_accuracy_scorer, greater_is_better=True)
        
        logger.info("Starting grid search...")
        grid_search = GridSearchCV(estimator=model, param_grid=param_grid,
                                 scoring=scorer, cv=tscv, verbose=1, n_jobs=-1)
        grid_search.fit(X_train, y_train)
        
        logger.info(f"Best parameters: {grid_search.best_params_}")
        logger.info(f"Best score: {grid_search.best_score_:.2f}%")
        
        # Train final model
        final_model = grid_search.best_estimator_
        
        # Evaluate on test set
        y_pred = final_model.predict(X_test)
        mae = mean_absolute_error(y_test, y_pred)
        rmse = np.sqrt(mean_squared_error(y_test, y_pred))
        directional_acc = directional_accuracy_scorer(y_test, y_pred)
        
        logger.info("Final Model Performance:")
        logger.info(f"  Test MAE: {mae:.4f}")
        logger.info(f"  Test RMSE: {rmse:.4f}")
        logger.info(f"  Test Directional Accuracy: {directional_acc:.2f}%")
        
        # Save model
        model_file = f"models/xgboost_simple_{ticker}.pkl"
        joblib.dump(final_model, model_file)
        logger.info(f"✓ Model saved to: {model_file}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Error training {ticker}: {e}")
        return False


def main():
    """Main function to train simple models for all tickers."""
    logger.info("Starting Simple Directional Training")
    logger.info("=" * 60)
    
    # Define tickers and their corresponding CSV files
    tickers_data = [
        ("NASDAQ_CLSK", "walk-foward-csv/NASDAQ_CLSK_2019_2021.csv"),
        ("NASDAQ_SOFI", "walk-foward-csv/NASDAQ_SOFI, 240_70e2c.csv"),
        ("NYSE_DIS", "walk-foward-csv/NYSE_DIS, 120_7f8b5.csv"),
        ("NYSE_TSM", "walk-foward-csv/NYSE_TSM, 120_40e6d.csv"),
        ("NYSE_SMR", "walk-foward-csv/NYSE_SMR, 120_a9dcb.csv")
    ]
    
    # Create models directory
    Path("models").mkdir(exist_ok=True)
    
    successful_tickers = []
    failed_tickers = []
    
    for ticker, csv_file in tickers_data:
        if Path(csv_file).exists():
            success = train_simple_model(ticker, csv_file)
            if success:
                successful_tickers.append(ticker)
            else:
                failed_tickers.append(ticker)
        else:
            logger.warning(f"CSV file not found: {csv_file}")
            failed_tickers.append(ticker)
    
    # Summary
    logger.info(f"\n{'='*60}")
    logger.info("SIMPLE TRAINING SUMMARY")
    logger.info(f"{'='*60}")
    logger.info(f"Successful: {len(successful_tickers)} tickers")
    for ticker in successful_tickers:
        logger.info(f"  ✓ {ticker}")
    
    if failed_tickers:
        logger.info(f"Failed: {len(failed_tickers)} tickers")
        for ticker in failed_tickers:
            logger.info(f"  ❌ {ticker}")
    
    logger.info(f"\nModels saved in: models/")
    logger.info(f"Engineered features saved as: simple_engineered_*.csv")
    
    return successful_tickers, failed_tickers


if __name__ == "__main__":
    successful, failed = main()
