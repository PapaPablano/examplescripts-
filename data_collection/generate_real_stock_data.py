#!/usr/bin/env python3
"""
Generate Real Stock Data for Multi-Timeframe KDJ Testing

Downloads real stock data for the stocks being used in the project.
"""

import sys
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

from generate_test_data import generate_test_dataset, download_real_stock_data, add_target_column, validate_data, split_data

# List of stocks to download
STOCKS = [
    ('CRWD', 'NASDAQ_CRWD'),
    ('CLSK', 'NASDAQ_CLSK'),
    ('SOFI', 'NASDAQ_SOFI'),
    ('DIS', 'NYSE_DIS'),
    ('SMR', 'NYSE_SMR'),
    ('TSM', 'NYSE_TSM'),
]

PERIODS = ['1y', '2y']  # Download both 1-year and 2-year data
INTERVALS = ['1d', '1h']  # Daily and 1-hour intervals (15m not available for long periods)


def download_all_stocks():
    """Download data for all stocks."""
    
    print("="*80)
    print("REAL STOCK DATA DOWNLOADER")
    print("="*80)
    print()
    
    # Check if yfinance is available
    try:
        import yfinance as yf
        print("✓ yfinance is available")
    except ImportError:
        print("❌ yfinance is not installed")
        print("   Install with: pip install yfinance")
        return
    
    print(f"\nStocks to download: {[s[0] for s in STOCKS]}")
    print(f"Periods: {PERIODS}")
    print(f"Intervals: {INTERVALS}")
    print()
    
    downloaded = []
    
    for symbol, full_name in STOCKS:
        for period in PERIODS:
            for interval in INTERVALS:
                try:
                    output_file = f"data_{full_name}_{period}_{interval}.csv"
                    
                    print(f"\n{'='*80}")
                    print(f"Downloading: {symbol} ({full_name})")
                    print(f"Period: {period}, Interval: {interval}")
                    print(f"{'='*80}")
                    
                    # Download data
                    df = download_real_stock_data(symbol, period, interval)
                    
                    # Add target column
                    df = add_target_column(df)
                    
                    # Validate
                    validate_data(df)
                    
                    # Save full dataset
                    df.to_csv(output_file, index=False)
                    print(f"\n✓ Saved to: {output_file}")
                    
                    # Split and save
                    train_df, val_df, test_df = split_data(df)
                    
                    base_name = Path(output_file).stem
                    train_file = f"{base_name}_train.csv"
                    val_file = f"{base_name}_val.csv"
                    test_file = f"{base_name}_test.csv"
                    
                    train_df.to_csv(train_file, index=False)
                    val_df.to_csv(val_file, index=False)
                    test_df.to_csv(test_file, index=False)
                    
                    print(f"✓ Train set: {train_file} ({len(train_df)} samples)")
                    print(f"✓ Val set:   {val_file} ({len(val_df)} samples)")
                    print(f"✓ Test set:  {test_file} ({len(test_df)} samples)")
                    
                    downloaded.append({
                        'symbol': symbol,
                        'file': output_file,
                        'samples': len(df),
                        'period': period,
                        'interval': interval
                    })
                    
                except Exception as e:
                    print(f"❌ Failed to download {symbol} ({period}, {interval}): {e}")
                    continue
    
    # Print summary
    print("\n" + "="*80)
    print("DOWNLOAD SUMMARY")
    print("="*80)
    
    if downloaded:
        print(f"\nSuccessfully downloaded {len(downloaded)} datasets:\n")
        for item in downloaded:
            print(f"  {item['symbol']:6s} - {item['period']:3s} {item['interval']:3s} - {item['samples']:6d} samples - {item['file']}")
        print("\n✓ All data ready for training!")
    else:
        print("\n❌ No data downloaded")
    
    print("\nNext steps:")
    print("  1. Choose a dataset to use")
    print("  2. Train: python train_multi_timeframe_kdj_system.py <dataset>_train.csv")
    print("  3. Validate: python validate_kdj_performance.py <dataset>_test.csv")
    print()


if __name__ == "__main__":
    download_all_stocks()
