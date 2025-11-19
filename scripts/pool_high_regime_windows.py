#!/usr/bin/env python3
"""
Pool HIGH Regime Windows for Unified Training

This script pools HIGH volatility regime windows from multiple stocks
to create a unified dataset for training models on volatile market conditions.
"""

import pandas as pd
import numpy as np
import logging
from pathlib import Path
from typing import List, Dict, Tuple
import json
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def detect_volatility_regimes(data: pd.DataFrame, lookback: int = 20) -> pd.Series:
    """
    Detect volatility regimes using rolling standard deviation.
    
    Args:
        data: DataFrame with 'close' column
        lookback: Rolling window for volatility calculation
    
    Returns:
        Series with regime labels: 'LOW', 'MEDIUM', 'HIGH', 'TRANSITION'
    """
    if 'close' not in data.columns:
        raise ValueError("Data must contain 'close' column")
    
    # Calculate rolling volatility (standard deviation of returns)
    returns = data['close'].pct_change().dropna()
    rolling_vol = returns.rolling(window=lookback).std()
    
    # Calculate volatility percentiles
    vol_25 = rolling_vol.quantile(0.25)
    vol_75 = rolling_vol.quantile(0.75)
    vol_90 = rolling_vol.quantile(0.90)
    
    # Classify regimes - create series with same index as data
    regimes = pd.Series(index=data.index, dtype='object')
    regimes[:] = 'MEDIUM'  # Default to medium
    
    # Map rolling_vol index to data index
    for idx in rolling_vol.index:
        if idx in data.index:
            if rolling_vol[idx] <= vol_25:
                regimes[idx] = 'LOW'
            elif rolling_vol[idx] <= vol_75:
                regimes[idx] = 'MEDIUM'
            elif rolling_vol[idx] <= vol_90:
                regimes[idx] = 'HIGH'
            else:
                regimes[idx] = 'HIGH'  # Very high volatility
    
    # Detect transitions (rapid changes in volatility)
    vol_change = rolling_vol.pct_change().abs()
    transition_threshold = vol_change.quantile(0.8)  # Top 20% of changes
    
    for idx in vol_change.index:
        if idx in data.index and vol_change[idx] > transition_threshold:
            regimes[idx] = 'TRANSITION'
    
    return regimes


def load_ticker_data(ticker: str) -> pd.DataFrame:
    """Load engineered data for a ticker."""
    # Try different file patterns
    possible_files = [
        f"engineered_NASDAQ_{ticker}.csv",
        f"engineered_NYSE_{ticker}.csv",
        f"simple_engineered_NASDAQ_{ticker}.csv",
        f"simple_engineered_NYSE_{ticker}.csv"
    ]
    
    for file_path in possible_files:
        if Path(file_path).exists():
            logger.info(f"Loading {ticker} data from {file_path}")
            df = pd.read_csv(file_path)
            
            # Ensure timestamp column
            if 'timestamp' not in df.columns:
                df['timestamp'] = pd.date_range(start='2020-01-01', periods=len(df), freq='D')
                df = df.set_index('timestamp')
            else:
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                df = df.set_index('timestamp')
            
            return df
    
    raise FileNotFoundError(f"No data file found for ticker {ticker}")


def pool_high_regime_windows(tickers: List[str], min_high_windows: int = 30) -> pd.DataFrame:
    """
    Pool HIGH volatility regime windows from multiple stocks.
    
    Args:
        tickers: List of ticker symbols to pool from
        min_high_windows: Minimum number of HIGH regime windows required
    
    Returns:
        Combined DataFrame with HIGH regime windows from all stocks
    """
    logger.info("=" * 70)
    logger.info("POOLING HIGH REGIME WINDOWS")
    logger.info("=" * 70)
    
    high_regime_data = []
    total_windows = 0
    
    for ticker in tickers:
        try:
            # Load data
            data = load_ticker_data(ticker)
            
            # Detect regimes
            regimes = detect_volatility_regimes(data)
            
            # Extract HIGH regime windows
            high_windows = data[regimes == 'HIGH'].copy()
            
            if len(high_windows) > 0:
                high_windows['ticker'] = ticker  # Track source
                high_windows['regime'] = 'HIGH'
                high_windows['window_id'] = f"{ticker}_{len(high_regime_data)}"
                
                high_regime_data.append(high_windows)
                total_windows += len(high_windows)
                
                logger.info(f"{ticker}: {len(high_windows)} HIGH regime windows")
            else:
                logger.warning(f"{ticker}: No HIGH regime windows found")
                
        except Exception as e:
            logger.error(f"Error processing {ticker}: {e}")
            continue
    
    if not high_regime_data:
        raise ValueError("No HIGH regime windows found in any ticker")
    
    # Combine all HIGH regime data
    combined = pd.concat(high_regime_data, ignore_index=True)
    
    logger.info(f"\nTotal HIGH regime windows: {len(combined)}")
    logger.info(f"Window distribution by ticker:")
    for ticker in combined['ticker'].unique():
        count = len(combined[combined['ticker'] == ticker])
        logger.info(f"  {ticker}: {count} windows")
    
    if len(combined) < min_high_windows:
        logger.warning(f"⚠️  Only {len(combined)} HIGH regime windows found, less than target {min_high_windows}")
        logger.warning("   Consider including more tickers or relaxing regime thresholds")
    else:
        logger.info(f"✅ Sufficient HIGH regime windows: {len(combined)} >= {min_high_windows}")
    
    return combined


def create_unified_features(combined_data: pd.DataFrame) -> pd.DataFrame:
    """Create unified features for the pooled HIGH regime data."""
    logger.info("Creating unified features for pooled data...")
    
    # Ensure we have basic OHLC data
    required_cols = ['open', 'high', 'low', 'close']
    missing_cols = [col for col in required_cols if col not in combined_data.columns]
    
    if missing_cols:
        logger.warning(f"Missing required columns: {missing_cols}")
        # Use available columns or create dummy data
        for col in missing_cols:
            if col == 'close':
                combined_data[col] = combined_data.get('Close', 100.0)
            else:
                combined_data[col] = combined_data.get('Close', 100.0)
    
    # Create basic technical features
    df = combined_data.copy()
    
    # Price features
    df['close_lag_1'] = df.groupby('ticker')['close'].shift(1)
    df['close_lag_2'] = df.groupby('ticker')['close'].shift(2)
    df['close_lag_5'] = df.groupby('ticker')['close'].shift(5)
    
    # Returns
    df['close_return_1'] = df.groupby('ticker')['close'].pct_change(1)
    df['close_return_5'] = df.groupby('ticker')['close'].pct_change(5)
    
    # Moving averages
    df['close_ma_5'] = df.groupby('ticker')['close'].rolling(5).mean().reset_index(0, drop=True)
    df['close_ma_10'] = df.groupby('ticker')['close'].rolling(10).mean().reset_index(0, drop=True)
    
    # Volatility
    df['close_std_5'] = df.groupby('ticker')['close'].rolling(5).std().reset_index(0, drop=True)
    df['close_std_10'] = df.groupby('ticker')['close'].rolling(10).std().reset_index(0, drop=True)
    
    # Volume features (if available)
    if 'volume' in df.columns or 'Volume' in df.columns:
        vol_col = 'volume' if 'volume' in df.columns else 'Volume'
        df['volume_ma_5'] = df.groupby('ticker')[vol_col].rolling(5).mean().reset_index(0, drop=True)
        df['volume_ma_10'] = df.groupby('ticker')[vol_col].rolling(10).mean().reset_index(0, drop=True)
    
    # Create target (next period's close)
    df['target'] = df.groupby('ticker')['close'].shift(-1)
    
    # Remove rows with missing target
    df = df.dropna(subset=['target'])
    
    logger.info(f"Unified features created: {df.shape[0]} samples, {df.shape[1]} features")
    
    return df


def save_pooled_data(combined_data: pd.DataFrame, output_dir: str = "validation_results/high_regime_pooling"):
    """Save the pooled HIGH regime data."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Save raw pooled data
    raw_file = output_path / f"high_regime_pooled_{timestamp}.csv"
    combined_data.to_csv(raw_file, index=False)
    logger.info(f"Raw pooled data saved to: {raw_file}")
    
    # Save unified features
    features_file = output_path / f"high_regime_features_{timestamp}.csv"
    unified_features = create_unified_features(combined_data)
    unified_features.to_csv(features_file, index=False)
    logger.info(f"Unified features saved to: {features_file}")
    
    # Save metadata
    metadata = {
        'timestamp': timestamp,
        'total_windows': len(combined_data),
        'tickers': combined_data['ticker'].unique().tolist(),
        'window_distribution': combined_data['ticker'].value_counts().to_dict(),
        'date_range': {
            'start': str(combined_data.index.min()) if hasattr(combined_data, 'index') else 'unknown',
            'end': str(combined_data.index.max()) if hasattr(combined_data, 'index') else 'unknown'
        },
        'features_created': len(unified_features.columns),
        'samples_with_features': len(unified_features)
    }
    
    metadata_file = output_path / f"high_regime_metadata_{timestamp}.json"
    with open(metadata_file, 'w') as f:
        json.dump(metadata, f, indent=2)
    logger.info(f"Metadata saved to: {metadata_file}")
    
    return raw_file, features_file, metadata_file


def main():
    """Main function to pool HIGH regime windows."""
    # Define tickers to pool from
    tickers = ['CLSK', 'CRWD', 'TSM', 'SMR', 'SOFI', 'DIS']
    
    try:
        # Pool HIGH regime windows
        pooled_data = pool_high_regime_windows(tickers, min_high_windows=30)
        
        # Save pooled data
        raw_file, features_file, metadata_file = save_pooled_data(pooled_data)
        
        logger.info("\n" + "=" * 70)
        logger.info("HIGH REGIME POOLING COMPLETE!")
        logger.info("=" * 70)
        logger.info(f"✓ Raw data: {raw_file}")
        logger.info(f"✓ Features: {features_file}")
        logger.info(f"✓ Metadata: {metadata_file}")
        
        return True
        
    except Exception as e:
        logger.error(f"Error in HIGH regime pooling: {e}")
        return False


if __name__ == "__main__":
    success = main()
    
    if success:
        logger.info("\n✅ HIGH regime pooling completed successfully!")
    else:
        logger.error("\n❌ HIGH regime pooling failed!")
        exit(1)
