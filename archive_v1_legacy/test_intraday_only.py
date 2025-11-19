#!/usr/bin/env python
"""
Quick test for intraday intervals (which don't hit daily rate limits).
"""

import os
import sys
import datetime as dt
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from option_analysis.data_providers import AlphaVantageClient, AlphaConfig


def test_intraday_intervals():
    """Test only intraday intervals to avoid daily rate limit."""
    api_key = os.getenv("ALPHAVANTAGE_API_KEY")
    if not api_key:
        print("❌ Error: ALPHAVANTAGE_API_KEY not set")
        return False
    
    cfg = AlphaConfig(api_key=api_key)
    client = AlphaVantageClient(cfg)
    
    intervals = ["1min", "5min", "10min", "15min", "30min", "60min", "1h"]
    
    print("=" * 60)
    print("Intraday Intervals Test (won't hit daily rate limit)")
    print("=" * 60)
    
    start = dt.datetime(2025, 10, 15)
    end = dt.datetime(2025, 10, 22)
    
    passed = 0
    for interval in intervals:
        try:
            print(f"\nTesting: {interval}")
            df = client.fetch("IBM", start=start, end=end, interval=interval)
            
            # Verify
            if len(df) == 0:
                print(f"  ❌ Empty DataFrame")
                continue
            
            if "close" not in df.columns:
                print(f"  ❌ Missing 'close' column")
                continue
            
            if df["close"].isna().any():
                print(f"  ❌ NaN values in close prices")
                continue
            
            print(f"  ✅ PASS ({len(df)} bars, close={df['close'].min():.2f}-{df['close'].max():.2f})")
            passed += 1
        except Exception as e:
            print(f"  ❌ FAIL: {e}")
    
    print("\n" + "=" * 60)
    print(f"Summary: {passed}/{len(intervals)} intervals passed")
    print("=" * 60)
    
    return passed == len(intervals)


if __name__ == "__main__":
    success = test_intraday_intervals()
    sys.exit(0 if success else 1)
