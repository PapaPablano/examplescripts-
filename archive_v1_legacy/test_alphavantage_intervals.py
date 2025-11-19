#!/usr/bin/env python
"""
Test script for Alpha Vantage interval coverage.
Verifies all supported intervals return sorted, non-empty OHLCV frames.
"""

import os
import sys
import datetime as dt
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from option_analysis.data_providers import AlphaVantageClient, AlphaConfig


def get_api_key() -> str:
    """Get API key from secrets or environment."""
    try:
        # Try Streamlit secrets first (if running in Streamlit context)
        import streamlit as st
        return st.secrets.get("ALPHAVANTAGE_API_KEY", "")
    except Exception:
        pass
    
    # Fall back to environment
    return os.getenv("ALPHAVANTAGE_API_KEY", "")


def smoke_test(interval: str, symbol: str = "IBM"):
    """
    Smoke test for a single interval.
    
    Verifies:
    - Response is non-empty
    - Required columns present
    - Timestamps are sorted
    - Close prices are numeric
    """
    print(f"\n{'='*60}")
    print(f"Testing interval: {interval}")
    print(f"{'='*60}")
    
    api_key = get_api_key()
    if not api_key:
        print("❌ SKIP: ALPHAVANTAGE_API_KEY not set")
        return False
    
    try:
        cfg = AlphaConfig(api_key=api_key)
        cli = AlphaVantageClient(cfg)
        
        end = dt.datetime.utcnow()
        start = end - dt.timedelta(days=7)
        
        print(f"Fetching {symbol} from {start.date()} to {end.date()}")
        df = cli.fetch(symbol=symbol, start=start, end=end, interval=interval)
        
        # Check 1: Non-empty
        assert not df.empty, f"Empty DataFrame"
        print(f"✓ Non-empty: {len(df)} rows")
        
        # Check 2: Required columns
        required_cols = {"timestamp", "close"}
        assert required_cols.issubset(df.columns), f"Missing columns: {required_cols - set(df.columns)}"
        print(f"✓ Has required columns: {sorted(df.columns)}")
        
        # Check 3: Timestamps sorted
        assert df["timestamp"].is_monotonic_increasing, "Timestamps not sorted"
        print(f"✓ Timestamps sorted: {df['timestamp'].min()} to {df['timestamp'].max()}")
        
        # Check 4: Close prices numeric
        assert df["close"].dtype in ("float64", "float32"), f"Close not numeric: {df['close'].dtype}"
        print(f"✓ Close prices numeric: min={df['close'].min():.2f}, max={df['close'].max():.2f}")
        
        # Check 5: No NaNs in close
        assert not df["close"].isna().any(), "NaNs in close prices"
        print(f"✓ No NaN values in close prices")
        
        print(f"✅ PASS: {interval}")
        return True
        
    except Exception as e:
        print(f"❌ FAIL: {interval}")
        print(f"   Error: {type(e).__name__}: {str(e)}")
        return False


def main():
    """Run smoke tests for all supported intervals."""
    print("\n" + "="*60)
    print("Alpha Vantage Interval Coverage Test Suite")
    print("="*60)
    
    intervals = [
        "1min", "5min", "10min", "15min", "30min", "60min", "1h",  # Intraday
        "1d", "1day", "daily",                                      # Daily
        "1w", "1week", "weekly",                                    # Weekly
        "1mo", "1month", "monthly"                                  # Monthly
    ]
    
    results = {}
    for iv in intervals:
        results[iv] = smoke_test(iv)
    
    # Summary
    print("\n" + "="*60)
    print("Summary")
    print("="*60)
    
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    
    print(f"\nPassed: {passed}/{total}")
    print("\nResults by interval:")
    for iv, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {status:10} {iv}")
    
    if passed == total:
        print(f"\n🎉 All {total} intervals passed!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} interval(s) failed")
        print("\nNote: The free Alpha Vantage API has a 25 requests/day limit.")
        print("If tests failed with 'rate limit' errors, this is expected.")
        print("Wait 24 hours or upgrade to a paid tier for more requests.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
