#!/usr/bin/env python3
"""
Batch Directional Training Script

This script processes all walk-forward CSV files, creates engineered features,
and trains directional XGBoost models for each ticker.
"""

import pandas as pd
import numpy as np
import logging
from pathlib import Path
import sys
from datetime import datetime
import subprocess

# Add the main production system to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'main_production_system'))

from core.advanced_directional_features import AdvancedDirectionalFeatures

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def create_engineered_features(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Create engineered features for a given ticker's data."""
    logger.info(f"Creating engineered features for {ticker}...")
    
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
    
    # Add advanced directional features
    try:
        advanced_features = AdvancedDirectionalFeatures()
        advanced_df = advanced_features.create_advanced_directional_features(df)
        
        # Combine features
        feature_cols = [col for col in df.columns if col not in ['timestamp', 'target', 'time', 'volatility_regime']]
        combined_features = pd.concat([df[feature_cols], advanced_df], axis=1)
    except Exception as e:
        logger.warning(f"Advanced features failed for {ticker}: {e}. Using basic features only.")
        combined_features = df
    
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
    
    # Add target back
    combined_features['target'] = df['target'].loc[combined_features.index]
    
    # Reset index to have timestamp as a column
    combined_features = combined_features.reset_index()
    
    logger.info(f"✓ Created {len(combined_features)} engineered features for {ticker}")
    return combined_features


def process_ticker(ticker: str, csv_file: str) -> bool:
    """Process a single ticker: load data, create features, and train model."""
    logger.info(f"\n{'='*60}")
    logger.info(f"PROCESSING TICKER: {ticker}")
    logger.info(f"{'='*60}")
    
    try:
        # Load data
        logger.info(f"Loading data from: {csv_file}")
        df = pd.read_csv(csv_file)
        logger.info(f"Loaded {len(df)} rows for {ticker}")
        
        # Create engineered features
        engineered_df = create_engineered_features(df, ticker)
        
        if engineered_df.empty:
            logger.error(f"No engineered features created for {ticker}")
            return False
        
        # Save engineered features
        engineered_file = f"engineered_{ticker}.csv"
        engineered_df.to_csv(engineered_file, index=False)
        logger.info(f"✓ Saved engineered features to: {engineered_file}")
        
        # Train XGBoost model
        logger.info(f"Training XGBoost model for {ticker}...")
        model_file = f"models/xgboost_directional_{ticker}.pkl"
        
        cmd = [
            "python3", 
            "main_production_system/core/xgboost_directional_tuning.py",
            engineered_file,
            "--use-directional-loss",
            "--model-output", model_file,
            "--n-splits", "3",  # Reduced for faster training
            "--test-fraction", "0.15"  # Reduced for faster training
        ]
        
        logger.info(f"Running command: {' '.join(cmd)}")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)  # 30 min timeout
        
        if result.returncode == 0:
            logger.info(f"✓ Successfully trained model for {ticker}")
            logger.info(f"Model saved to: {model_file}")
            return True
        else:
            logger.error(f"❌ Training failed for {ticker}")
            logger.error(f"Error: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        logger.error(f"❌ Training timed out for {ticker}")
        return False
    except Exception as e:
        logger.error(f"❌ Error processing {ticker}: {e}")
        return False


def main():
    """Main function to process all tickers."""
    logger.info("Starting Batch Directional Training")
    logger.info("=" * 60)
    
    # Define tickers and their corresponding CSV files
    tickers_data = [
        ("NASDAQ_CRWD", "walk-foward-csv/NASDAQ_CRWD, 120_057c1.csv"),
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
            success = process_ticker(ticker, csv_file)
            if success:
                successful_tickers.append(ticker)
            else:
                failed_tickers.append(ticker)
        else:
            logger.warning(f"CSV file not found: {csv_file}")
            failed_tickers.append(ticker)
    
    # Summary
    logger.info(f"\n{'='*60}")
    logger.info("BATCH TRAINING SUMMARY")
    logger.info(f"{'='*60}")
    logger.info(f"Successful: {len(successful_tickers)} tickers")
    for ticker in successful_tickers:
        logger.info(f"  ✓ {ticker}")
    
    if failed_tickers:
        logger.info(f"Failed: {len(failed_tickers)} tickers")
        for ticker in failed_tickers:
            logger.info(f"  ❌ {ticker}")
    
    logger.info(f"\nModels saved in: models/")
    logger.info(f"Engineered features saved as: engineered_*.csv")
    
    return successful_tickers, failed_tickers


if __name__ == "__main__":
    successful, failed = main()
