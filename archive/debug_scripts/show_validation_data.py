#!/usr/bin/env python3
"""
Show the data used in the TSM walk-forward validation
"""

import pandas as pd
import yfinance as yf
from datetime import datetime
import numpy as np

def download_and_show_data(symbol='TSM', period='2y'):
    """Download and display the data used in validation."""
    
    print("="*80)
    print(f"TSM VALIDATION DATA ANALYSIS")
    print("="*80)
    print(f"Symbol: {symbol}")
    print(f"Period: {period}")
    print(f"Downloaded: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    data = {}
    
    # Download 1hr data
    print("📊 Downloading 1-hour data...")
    df_1hr = yf.download(symbol, period=period, interval='1h', progress=False)
    if isinstance(df_1hr.columns, pd.MultiIndex):
        df_1hr.columns = df_1hr.columns.get_level_values(0).str.lower()
    else:
        df_1hr.columns = df_1hr.columns.str.lower()
    data['1hr'] = df_1hr
    
    print(f"✅ 1hr data: {len(df_1hr)} samples")
    print(f"   Date range: {df_1hr.index[0]} to {df_1hr.index[-1]}")
    print(f"   Columns: {list(df_1hr.columns)}")
    print()
    
    # Create 15min data (simulating 10min)
    print("📊 Creating 15-minute data (simulating 10min)...")
    df_10min = pd.DataFrame()
    df_10min['open'] = df_1hr['open'].resample('15min').first()
    df_10min['high'] = df_1hr['high'].resample('15min').max()
    df_10min['low'] = df_1hr['low'].resample('15min').min()
    df_10min['close'] = df_1hr['close'].resample('15min').last()
    df_10min['volume'] = df_1hr['volume'].resample('15min').sum()
    df_10min = df_10min.dropna()
    data['10min'] = df_10min
    
    print(f"✅ 10min data: {len(df_10min)} samples")
    print(f"   Date range: {df_10min.index[0]} to {df_10min.index[-1]}")
    print()
    
    # Create 4hr data
    print("📊 Creating 4-hour data...")
    df_4hr = pd.DataFrame()
    df_4hr['open'] = df_1hr['open'].resample('4h').first()
    df_4hr['high'] = df_1hr['high'].resample('4h').max()
    df_4hr['low'] = df_1hr['low'].resample('4h').min()
    df_4hr['close'] = df_1hr['close'].resample('4h').last()
    df_4hr['volume'] = df_1hr['volume'].resample('4h').sum()
    df_4hr = df_4hr.dropna()
    data['4hr'] = df_4hr
    
    print(f"✅ 4hr data: {len(df_4hr)} samples")
    print(f"   Date range: {df_4hr.index[0]} to {df_4hr.index[-1]}")
    print()
    
    # Download daily data
    print("📊 Downloading daily data...")
    df_daily = yf.download(symbol, period=period, interval='1d', progress=False)
    if isinstance(df_daily.columns, pd.MultiIndex):
        df_daily.columns = df_daily.columns.get_level_values(0).str.lower()
    else:
        df_daily.columns = df_daily.columns.str.lower()
    data['daily'] = df_daily
    
    print(f"✅ Daily data: {len(df_daily)} samples")
    print(f"   Date range: {df_daily.index[0]} to {df_daily.index[-1]}")
    print()
    
    # Download weekly data
    print("📊 Downloading weekly data...")
    df_weekly = yf.download(symbol, period=period, interval='1wk', progress=False)
    if isinstance(df_weekly.columns, pd.MultiIndex):
        df_weekly.columns = df_weekly.columns.get_level_values(0).str.lower()
    else:
        df_weekly.columns = df_weekly.columns.str.lower()
    data['weekly'] = df_weekly
    
    print(f"✅ Weekly data: {len(df_weekly)} samples")
    print(f"   Date range: {df_weekly.index[0]} to {df_weekly.index[-1]}")
    print()
    
    # Show sample data for each timeframe
    print("="*80)
    print("SAMPLE DATA PREVIEW")
    print("="*80)
    
    for name, df in data.items():
        print(f"\n📈 {name.upper()} DATA (First 5 rows):")
        print("-" * 60)
        print(df.head())
        print(f"\n📈 {name.upper()} DATA (Last 5 rows):")
        print("-" * 60)
        print(df.tail())
        print()
    
    # Show price statistics
    print("="*80)
    print("PRICE STATISTICS")
    print("="*80)
    
    for name, df in data.items():
        print(f"\n📊 {name.upper()} PRICE STATS:")
        print("-" * 40)
        print(f"Close Price Range: ${df['close'].min():.2f} - ${df['close'].max():.2f}")
        print(f"Average Close: ${df['close'].mean():.2f}")
        print(f"Price Volatility (std): ${df['close'].std():.2f}")
        print(f"Total Volume: {df['volume'].sum():,.0f}")
        print(f"Average Volume: {df['volume'].mean():,.0f}")
        print()
    
    # Show walk-forward fold structure
    print("="*80)
    print("WALK-FORWARD FOLD STRUCTURE")
    print("="*80)
    
    total_samples = len(df_4hr)
    n_folds = 10
    fold_size = total_samples // n_folds
    
    print(f"Total 4hr samples: {total_samples}")
    print(f"Number of folds: {n_folds}")
    print(f"Fold size: {fold_size} samples")
    print(f"Train size per fold: {int(fold_size * 0.8)} samples")
    print(f"Test size per fold: {int(fold_size * 0.2)} samples")
    print()
    
    print("Fold breakdown:")
    for i in range(n_folds):
        fold_start = i * fold_size
        fold_end = min((i + 1) * fold_size, total_samples)
        train_end = fold_start + int((fold_end - fold_start) * 0.8)
        
        if fold_end - fold_start >= 50:  # Only show valid folds
            train_start_date = df_4hr.index[fold_start]
            train_end_date = df_4hr.index[train_end-1]
            test_start_date = df_4hr.index[train_end]
            test_end_date = df_4hr.index[fold_end-1]
            
            print(f"  Fold {i+1}:")
            print(f"    Train: {train_start_date} to {train_end_date} ({train_end-fold_start} samples)")
            print(f"    Test:  {test_start_date} to {test_end_date} ({fold_end-train_end} samples)")
            print()
    
    return data

if __name__ == "__main__":
    data = download_and_show_data()

