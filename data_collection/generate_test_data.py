#!/usr/bin/env python3
"""
Generate Test Data for Multi-Timeframe KDJ Ensemble

This script downloads real stock data or generates synthetic data
to properly test the multi-timeframe KDJ ensemble system.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys
from pathlib import Path

# Try to import yfinance for real data
try:
    import yfinance as yf
    YFINANCE_AVAILABLE = True
except ImportError:
    YFINANCE_AVAILABLE = False
    print("⚠️  yfinance not available. Will generate synthetic data.")
    print("   To use real data: pip install yfinance")


def download_real_stock_data(symbol: str = 'CRWD',
                             period: str = '2y',
                             interval: str = '5m') -> pd.DataFrame:
    """
    Download real stock data from Yahoo Finance.

    Args:
        symbol: Stock ticker (default: CRWD)
        period: Time period ('1d', '5d', '1mo', '3mo', '6mo', '1y', '2y', '5y', 'max')
        interval: Data interval ('1m', '2m', '5m', '15m', '30m', '60m', '90m', '1h', '1d', '5d', '1wk', '1mo', '3mo')

    Returns:
        DataFrame with OHLCV data
    """
    if not YFINANCE_AVAILABLE:
        raise ImportError("yfinance is not installed. Run: pip install yfinance")

    print(f"Downloading {symbol} data...")
    print(f"Period: {period}, Interval: {interval}")

    ticker = yf.Ticker(symbol)
    df = ticker.history(period=period, interval=interval)

    if df.empty:
        raise ValueError(f"No data downloaded for {symbol}")

    # Rename columns to lowercase
    df.columns = df.columns.str.lower()

    # Reset index to get timestamp as column
    df = df.reset_index()
    
    # Handle different timestamp column names
    timestamp_col = None
    for col in ['date', 'datetime', 'timestamp']:
        if col in df.columns:
            timestamp_col = col
            break
    
    if timestamp_col and timestamp_col != 'timestamp':
        df = df.rename(columns={timestamp_col: 'timestamp'})
    elif 'timestamp' not in df.columns:
        # If no timestamp column found, use index
        df['timestamp'] = df.index

    # Clean data
    df = df.dropna()

    print(f"Downloaded {len(df)} samples")
    print(f"Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")

    return df


def generate_synthetic_stock_data(n_samples: int = 5000,
                                  start_price: float = 100.0,
                                  volatility: float = 0.02,
                                  trend: float = 0.0001,
                                  regime_changes: int = 5) -> pd.DataFrame:
    """
    Generate synthetic stock data with realistic characteristics.

    Args:
        n_samples: Number of data points
        start_price: Starting price
        volatility: Daily volatility (0.02 = 2%)
        trend: Drift rate (0.0001 = slight uptrend)
        regime_changes: Number of regime transitions

    Returns:
        DataFrame with OHLCV data
    """
    print(f"Generating {n_samples} samples of synthetic data...")

    np.random.seed(42)  # For reproducibility

    # Generate timestamps (5-minute intervals)
    start_date = datetime.now() - timedelta(days=n_samples*5/288)  # ~5 samples per day
    timestamps = [start_date + timedelta(minutes=5*i) for i in range(n_samples)]

    # Generate price with regime changes
    prices = [start_price]
    current_vol = volatility
    current_trend = trend

    regime_switch_points = sorted(np.random.choice(n_samples, regime_changes, replace=False))
    regime_idx = 0

    for i in range(1, n_samples):
        # Check for regime change
        if regime_idx < len(regime_switch_points) and i >= regime_switch_points[regime_idx]:
            # Randomly change volatility and trend
            current_vol = volatility * np.random.uniform(0.5, 2.0)
            current_trend = trend * np.random.uniform(-2, 3)
            regime_idx += 1
            print(f"  Regime change at sample {i}: vol={current_vol:.4f}, trend={current_trend:.6f}")

        # Generate price change
        random_change = np.random.normal(current_trend, current_vol)
        new_price = prices[-1] * (1 + random_change)
        prices.append(max(new_price, 1.0))  # Prevent negative prices

    # Generate OHLCV from close prices
    df = pd.DataFrame({
        'timestamp': timestamps,
        'close': prices
    })

    # Generate OHLC from close
    df['open'] = df['close'].shift(1).fillna(df['close'])
    df['high'] = df[['open', 'close']].max(axis=1) * (1 + np.random.uniform(0, 0.01, n_samples))
    df['low'] = df[['open', 'close']].min(axis=1) * (1 - np.random.uniform(0, 0.01, n_samples))

    # Generate volume (correlated with price changes)
    price_changes = df['close'].pct_change().abs()
    base_volume = 1000000
    df['volume'] = (base_volume * (1 + price_changes * 10)).fillna(base_volume)

    # Ensure proper column order
    df = df[['timestamp', 'open', 'high', 'low', 'close', 'volume']]

    print(f"Generated data from {df['timestamp'].min()} to {df['timestamp'].max()}")
    print(f"Price range: ${df['close'].min():.2f} - ${df['close'].max():.2f}")

    return df


def add_target_column(df: pd.DataFrame, lookahead: int = 1) -> pd.DataFrame:
    """
    Add target column (future return) for training.

    Args:
        df: DataFrame with price data
        lookahead: How many periods ahead to predict (default: 1)

    Returns:
        DataFrame with target column
    """
    print(f"\nAdding target column (lookahead={lookahead})...")

    # Calculate future return
    df['target'] = df['close'].pct_change(lookahead).shift(-lookahead)

    # Remove last lookahead rows (no target)
    initial_len = len(df)
    df = df.dropna(subset=['target'])

    print(f"Removed {initial_len - len(df)} rows without target")
    print(f"Final dataset: {len(df)} samples")

    return df


def validate_data(df: pd.DataFrame) -> bool:
    """
    Validate that data is suitable for testing.

    Args:
        df: DataFrame to validate

    Returns:
        True if valid, raises ValueError if not
    """
    print("\nValidating data...")

    required_cols = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
    missing_cols = [col for col in required_cols if col not in df.columns]

    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")

    # Check for NaN values
    nan_counts = df[required_cols].isna().sum()
    if nan_counts.sum() > 0:
        print(f"⚠️  Warning: Found NaN values:")
        for col, count in nan_counts[nan_counts > 0].items():
            print(f"   {col}: {count} NaN values")
        raise ValueError("Data contains NaN values")

    # Check for negative prices
    price_cols = ['open', 'high', 'low', 'close']
    for col in price_cols:
        if (df[col] <= 0).any():
            raise ValueError(f"Found non-positive values in {col}")

    # Check OHLC relationships
    if not (df['high'] >= df['low']).all():
        raise ValueError("Found cases where high < low")

    if not ((df['high'] >= df['open']) & (df['high'] >= df['close'])).all():
        raise ValueError("Found cases where high < open or high < close")

    if not ((df['low'] <= df['open']) & (df['low'] <= df['close'])).all():
        raise ValueError("Found cases where low > open or low > close")

    # Check for sufficient data
    min_samples = 1000
    if len(df) < min_samples:
        raise ValueError(f"Insufficient data: {len(df)} samples (need at least {min_samples})")

    # Check for duplicates
    duplicates = df['timestamp'].duplicated().sum()
    if duplicates > 0:
        print(f"⚠️  Warning: Found {duplicates} duplicate timestamps")
        df = df.drop_duplicates(subset=['timestamp'], keep='first')

    print("✓ Data validation passed")
    print(f"  Samples: {len(df)}")
    print(f"  Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
    print(f"  Price range: ${df['close'].min():.2f} - ${df['close'].max():.2f}")

    return True


def split_data(df: pd.DataFrame, 
              train_ratio: float = 0.7,
              val_ratio: float = 0.1) -> tuple:
    """
    Split data into train/val/test sets.

    Args:
        df: DataFrame to split
        train_ratio: Ratio for training data
        val_ratio: Ratio for validation data (test gets remainder)

    Returns:
        Tuple of (train_df, val_df, test_df)
    """
    print(f"\nSplitting data (train={train_ratio:.0%}, val={val_ratio:.0%}, test={1-train_ratio-val_ratio:.0%})...")

    n = len(df)
    train_end = int(n * train_ratio)
    val_end = int(n * (train_ratio + val_ratio))

    train_df = df.iloc[:train_end].copy()
    val_df = df.iloc[train_end:val_end].copy()
    test_df = df.iloc[val_end:].copy()

    print(f"Train set: {len(train_df)} samples ({train_df['timestamp'].min()} to {train_df['timestamp'].max()})")
    print(f"Val set:   {len(val_df)} samples ({val_df['timestamp'].min()} to {val_df['timestamp'].max()})")
    print(f"Test set:  {len(test_df)} samples ({test_df['timestamp'].min()} to {test_df['timestamp'].max()})")

    return train_df, val_df, test_df


def generate_test_dataset(output_file: str = 'test_data.csv',
                         use_real_data: bool = True,
                         symbol: str = 'CRWD',
                         period: str = '2y',
                         interval: str = '5m',
                         n_synthetic: int = 5000) -> pd.DataFrame:
    """
    Main function to generate test dataset.

    Args:
        output_file: Output CSV filename
        use_real_data: If True, download real data; else generate synthetic
        symbol: Stock ticker for real data
        period: Time period for real data
        interval: Data interval for real data
        n_synthetic: Number of samples for synthetic data

    Returns:
        DataFrame with test data
    """
    print("="*80)
    print("TEST DATA GENERATOR FOR MULTI-TIMEFRAME KDJ ENSEMBLE")
    print("="*80)
    print()

    # Generate or download data
    if use_real_data and YFINANCE_AVAILABLE:
        try:
            df = download_real_stock_data(symbol, period, interval)
        except Exception as e:
            print(f"⚠️  Failed to download real data: {e}")
            print("   Falling back to synthetic data...")
            df = generate_synthetic_stock_data(n_synthetic)
    else:
        df = generate_synthetic_stock_data(n_synthetic)

    # Add target column
    df = add_target_column(df)

    # Validate data
    validate_data(df)

    # Split data
    train_df, val_df, test_df = split_data(df)

    # Save datasets
    output_dir = Path(output_file).parent
    output_dir.mkdir(parents=True, exist_ok=True)

    # Save full dataset
    df.to_csv(output_file, index=False)
    print(f"\n✓ Saved full dataset to: {output_file}")

    # Save splits
    base_name = Path(output_file).stem
    train_file = output_dir / f"{base_name}_train.csv"
    val_file = output_dir / f"{base_name}_val.csv"
    test_file = output_dir / f"{base_name}_test.csv"

    train_df.to_csv(train_file, index=False)
    val_df.to_csv(val_file, index=False)
    test_df.to_csv(test_file, index=False)

    print(f"✓ Saved train set to: {train_file}")
    print(f"✓ Saved val set to:   {val_file}")
    print(f"✓ Saved test set to:  {test_file}")

    # Print summary
    print("\n" + "="*80)
    print("DATA GENERATION COMPLETE")
    print("="*80)
    print(f"Total samples: {len(df)}")
    print(f"Train: {len(train_df)} ({len(train_df)/len(df)*100:.1f}%)")
    print(f"Val:   {len(val_df)} ({len(val_df)/len(df)*100:.1f}%)")
    print(f"Test:  {len(test_df)} ({len(test_df)/len(df)*100:.1f}%)")
    print()
    print("Next steps:")
    print(f"  1. Review the data: head {output_file}")
    print(f"  2. Train model: python train_multi_timeframe_kdj_system.py {train_file}")
    print(f"  3. Validate: python validate_kdj_performance.py {test_file}")
    print()

    return df


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Generate test data for multi-timeframe KDJ ensemble")
    parser.add_argument('--output', '-o', default='test_data.csv',
                       help='Output CSV filename (default: test_data.csv)')
    parser.add_argument('--symbol', '-s', default='CRWD',
                       help='Stock ticker for real data (default: CRWD)')
    parser.add_argument('--period', '-p', default='2y',
                       help='Time period for real data (default: 2y)')
    parser.add_argument('--interval', '-i', default='5m',
                       help='Data interval (default: 5m)')
    parser.add_argument('--synthetic', action='store_true',
                       help='Generate synthetic data instead of real')
    parser.add_argument('--samples', '-n', type=int, default=5000,
                       help='Number of synthetic samples (default: 5000)')

    args = parser.parse_args()

    # Generate dataset
    df = generate_test_dataset(
        output_file=args.output,
        use_real_data=not args.synthetic,
        symbol=args.symbol,
        period=args.period,
        interval=args.interval,
        n_synthetic=args.samples
    )
