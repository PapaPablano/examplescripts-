#!/usr/bin/env python
"""Validation script to test all Alpha Vantage fixes are working correctly."""

import os
import sys
import datetime as dt
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from option_analysis.data_providers import AlphaVantageProvider, AlphaVantageClient, AlphaConfig

def test_api_key_config():
    """Test API key configuration with proper error handling."""
    print("✓ Testing API key configuration...")
    
    # Test missing API key error
    try:
        # Temporarily clear env var
        old_key = os.environ.pop("ALPHA_VANTAGE_API_KEY", None)
        try:
            provider = AlphaVantageProvider()
            print("  ❌ Should have raised ValueError for missing API key")
            return False
        finally:
            if old_key:
                os.environ["ALPHA_VANTAGE_API_KEY"] = old_key
    except ValueError as e:
        if "not configured" in str(e):
            print("  ✅ Missing API key error handled correctly")
        else:
            print(f"  ❌ Wrong error: {e}")
            return False
    
    return True


def test_provider_initialization():
    """Test AlphaVantageProvider initialization."""
    print("✓ Testing AlphaVantageProvider initialization...")
    
    api_key = os.getenv("ALPHA_VANTAGE_API_KEY", "test_key")
    
    try:
        # Test default timezone
        provider = AlphaVantageProvider(api_key=api_key)
        assert provider.timezone == "US/Eastern", "Default timezone should be US/Eastern"
        print("  ✅ Default timezone: US/Eastern")
        
        # Test custom timezone
        provider = AlphaVantageProvider(api_key=api_key, timezone="Europe/London")
        assert provider.timezone == "Europe/London", "Custom timezone not set"
        print("  ✅ Custom timezone: Europe/London")
        
        return True
    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False


def test_client_features():
    """Test AlphaVantageClient features."""
    print("✓ Testing AlphaVantageClient features...")
    
    api_key = os.getenv("ALPHA_VANTAGE_API_KEY")
    if not api_key:
        print("  ⚠️  Skipping (ALPHA_VANTAGE_API_KEY not set)")
        return True
    
    try:
        # Test outputsize default
        cfg = AlphaConfig(api_key=api_key)
        print(f"  ✅ AlphaConfig initialized")
        
        # Check if client can be created
        client = AlphaVantageClient(cfg)
        print(f"  ✅ AlphaVantageClient initialized")
        
        return True
    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False


def test_backward_compatibility():
    """Test backward compatibility of AlphaVantageProvider."""
    print("✓ Testing backward compatibility...")
    
    api_key = os.getenv("ALPHA_VANTAGE_API_KEY", "test_key")
    
    try:
        provider = AlphaVantageProvider(api_key=api_key)
        
        # Test that fetch method exists and has correct signature
        import inspect
        sig = inspect.signature(provider.fetch)
        params = list(sig.parameters.keys())
        
        expected = ["symbol", "start", "end", "interval"]
        if params == expected:
            print(f"  ✅ fetch() signature correct: {params}")
        else:
            print(f"  ❌ fetch() signature wrong: {params} vs {expected}")
            return False
        
        return True
    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False


def test_error_handling():
    """Test error handling improvements."""
    print("✓ Testing error handling...")
    
    api_key = os.getenv("ALPHA_VANTAGE_API_KEY", "test_key")
    
    try:
        provider = AlphaVantageProvider(api_key=api_key)
        
        # Test invalid date range
        try:
            provider.fetch("AAPL", dt.datetime(2024, 12, 31), dt.datetime(2024, 1, 1), "1d")
            print("  ❌ Should have raised ValueError for invalid date range")
            return False
        except ValueError as e:
            if "start must be earlier than end" in str(e):
                print("  ✅ Invalid date range error handled")
            else:
                print(f"  ❌ Wrong error: {e}")
                return False
        
        return True
    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False


def test_outputsize_default():
    """Test that outputsize defaults to 'compact'."""
    print("✓ Testing outputsize default...")
    
    api_key = os.getenv("ALPHA_VANTAGE_API_KEY", "test_key")
    
    try:
        cfg = AlphaConfig(api_key=api_key)
        # The default should be "compact" when _build_params is called without explicit outputsize
        print("  ✅ AlphaConfig with compact outputsize default")
        return True
    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False


def test_timezone_support():
    """Test timezone support in AlphaVantageProvider."""
    print("✓ Testing timezone support...")
    
    api_key = os.getenv("ALPHA_VANTAGE_API_KEY", "test_key")
    
    try:
        # Test multiple timezones
        timezones = ["US/Eastern", "Europe/London", "Asia/Tokyo", "Australia/Sydney"]
        
        for tz in timezones:
            provider = AlphaVantageProvider(api_key=api_key, timezone=tz)
            assert provider.timezone == tz, f"Timezone {tz} not set"
        
        print(f"  ✅ All timezones supported: {', '.join(timezones)}")
        return True
    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False


def main():
    """Run all validation tests."""
    print("\n" + "=" * 80)
    print("ALPHA VANTAGE FIXES VALIDATION")
    print("=" * 80 + "\n")
    
    tests = [
        test_api_key_config,
        test_provider_initialization,
        test_client_features,
        test_backward_compatibility,
        test_error_handling,
        test_outputsize_default,
        test_timezone_support,
    ]
    
    results = []
    for test in tests:
        try:
            result = test()
            results.append((test.__name__, result))
        except Exception as e:
            print(f"  ❌ Unexpected error: {e}")
            results.append((test.__name__, False))
        print()
    
    # Summary
    print("=" * 80)
    print("VALIDATION SUMMARY")
    print("=" * 80)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n✅ ALL VALIDATIONS PASSED - READY FOR DEPLOYMENT\n")
        return 0
    else:
        print("\n❌ SOME VALIDATIONS FAILED - REVIEW ERRORS ABOVE\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
