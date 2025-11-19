#!/usr/bin/env python
"""
Unit test for response key extraction logic (no API calls, no rate limits).
Verifies that the RESP_KEYS and INTRADAY_RESP_KEYS are correctly mapped.
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from option_analysis.data_providers import (
    AlphaVantageClient, 
    AlphaConfig,
    RESP_KEYS,
    INTRADAY_RESP_KEYS,
)


def test_key_extraction():
    """Test that _extract_series uses the correct keys."""
    
    # Create a mock config and client
    cfg = AlphaConfig(api_key="test_key")
    client = AlphaVantageClient(cfg)
    
    print("=" * 70)
    print("Response Key Extraction Logic Test (No API Calls)")
    print("=" * 70)
    
    # Test intraday keys
    print("\n✓ Testing INTRADAY_RESP_KEYS extraction:")
    for interval, key in INTRADAY_RESP_KEYS.items():
        mock_response = {key: {"2025-10-21 16:00:00": {"4. close": "100.00"}}}
        try:
            result = client._extract_series("TIME_SERIES_INTRADAY", interval, mock_response)
            print(f"  ✅ {interval:8} → {key:30} (extracted: {bool(result)})")
        except Exception as e:
            print(f"  ❌ {interval:8} → {key:30} (ERROR: {e})")
            return False
    
    # Test daily key
    print("\n✓ Testing RESP_KEYS extraction (DAILY):")
    daily_key = RESP_KEYS["TIME_SERIES_DAILY"]
    mock_response = {daily_key: {"2025-10-21": {"4. close": "100.00"}}}
    try:
        result = client._extract_series("TIME_SERIES_DAILY", None, mock_response)
        print(f"  ✅ DAILY → {daily_key:30} (extracted: {bool(result)})")
    except Exception as e:
        print(f"  ❌ DAILY → {daily_key:30} (ERROR: {e})")
        return False
    
    # Test weekly key
    print("\n✓ Testing RESP_KEYS extraction (WEEKLY):")
    weekly_key = RESP_KEYS["TIME_SERIES_WEEKLY"]
    mock_response = {weekly_key: {"2025-10-21": {"4. close": "100.00"}}}
    try:
        result = client._extract_series("TIME_SERIES_WEEKLY", None, mock_response)
        print(f"  ✅ WEEKLY → {weekly_key:30} (extracted: {bool(result)})")
    except Exception as e:
        print(f"  ❌ WEEKLY → {weekly_key:30} (ERROR: {e})")
        return False
    
    # Test monthly key
    print("\n✓ Testing RESP_KEYS extraction (MONTHLY):")
    monthly_key = RESP_KEYS["TIME_SERIES_MONTHLY"]
    mock_response = {monthly_key: {"2025-10-21": {"4. close": "100.00"}}}
    try:
        result = client._extract_series("TIME_SERIES_MONTHLY", None, mock_response)
        print(f"  ✅ MONTHLY → {monthly_key:30} (extracted: {bool(result)})")
    except Exception as e:
        print(f"  ❌ MONTHLY → {monthly_key:30} (ERROR: {e})")
        return False
    
    # Test error case: wrong key
    print("\n✓ Testing error handling (wrong key):")
    mock_response = {"Wrong Key": {}}
    try:
        result = client._extract_series("TIME_SERIES_DAILY", None, mock_response)
        print(f"  ❌ Should have raised KeyError but didn't")
        return False
    except KeyError as e:
        print(f"  ✅ Correctly raised KeyError: {str(e)[:60]}...")
    
    print("\n" + "=" * 70)
    print("✅ ALL TESTS PASSED - Response keys are correctly mapped!")
    print("=" * 70)
    
    return True


if __name__ == "__main__":
    success = test_key_extraction()
    sys.exit(0 if success else 1)
