#!/usr/bin/env python3
"""Debug script to check data processing."""

import pandas as pd
import numpy as np
from pathlib import Path

def load_walk_forward_data(ticker: str) -> pd.DataFrame:
    """Load data from the walk-foward-csv directory."""
    data_dir = Path('walk-foward-csv')
    
    # Find the CSV file for this ticker
    files = list(data_dir.glob(f'{ticker}*.csv'))
    if not files:
        raise FileNotFoundError(f"No data file found for {ticker}")
    
    file_path = files[0]
    print(f"Loading {ticker} data from: {file_path}")
    
    df = pd.read_csv(file_path)
    
    # Standardize timestamp
    df['timestamp'] = pd.to_datetime(df['time'], unit='s')
    
    # Ensure we have OHLC data
    required_cols = ['open', 'high', 'low', 'close']
    if not all(col in df.columns for col in required_cols):
        raise ValueError(f"Missing required columns in {file_path}")
    
    # Sort by timestamp
    df = df.sort_values('timestamp').reset_index(drop=True)
    
    print(f"Original data shape: {df.shape}")
    print(f"Columns: {list(df.columns)}")
    
    return df

def create_engineered_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create engineered features for the data."""
    # Create a copy to avoid modifying original
    df = df.copy()
    
    print(f"Before feature engineering: {df.shape}")
    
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
    
    print(f"After feature engineering: {df.shape}")
    print(f"NaN counts per column:")
    nan_counts = df.isnull().sum()
    print(nan_counts[nan_counts > 0])
    
    # Fill NaN values with forward fill, then backward fill
    df = df.ffill().bfill()
    
    print(f"After fillna: {df.shape}")
    
    # Remove any remaining NaN values
    df = df.dropna()
    
    print(f"After dropna: {df.shape}")
    
    return df

if __name__ == "__main__":
    # Test with CRWD data
    try:
        data = load_walk_forward_data('NASDAQ_CRWD')
        engineered = create_engineered_features(data)
        print(f"Final data shape: {engineered.shape}")
        print(f"Sample data:")
        print(engineered.head())
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
