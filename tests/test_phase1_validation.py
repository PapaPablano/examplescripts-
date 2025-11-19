import sys
import time

sys.path.insert(0, ".")

from main_production_system.dashboard.core.data_pipeline import (  # noqa: E402
    load_market_data,
    load_and_engineer,
    validate_ohlcv,
)
from main_production_system.dashboard.core.feature_engine import (  # noqa: E402
    engineer_features,
    validate_features,
)


print("\n" + "=" * 60)
print("PHASE 1 VALIDATION TEST SUITE")
print("=" * 60)

# TEST 1: Load market data (yfinance)
print("\n[TEST 1] Loading market data from yfinance...")
try:
    df = load_market_data("AAPL", "1d", 30)
    assert len(df) > 0, "Data empty"
    assert validate_ohlcv(df), "OHLCV validation failed"
    print(f"✅ TEST 1 PASSED: Loaded {len(df)} rows")
except Exception as e:
    print(f"❌ TEST 1 FAILED: {e}")

# TEST 2: Feature engineering
print("\n[TEST 2] Engineering features...")
try:
    df_features = engineer_features(df)
    assert df_features.shape[1] > 10, "Too few features"
    assert validate_features(df_features), "Feature validation failed"
    print(f"✅ TEST 2 PASSED: Generated {df_features.shape[1]} features")
except Exception as e:
    print(f"❌ TEST 2 FAILED: {e}")

# TEST 3: Caching (second call should be faster)
print("\n[TEST 3] Testing cache performance...")
try:
    start = time.time()
    load_market_data("AAPL", "1d", 30)  # Warm cache
    first_call = time.time() - start

    start = time.time()
    load_market_data("AAPL", "1d", 30)  # Use cache
    second_call = time.time() - start

    speedup = first_call / second_call if second_call > 0 else float("inf")
    assert speedup > 2, f"Cache speedup insufficient: {speedup}x"
    print(
        f"✅ TEST 3 PASSED: Cache speedup {speedup:.1f}x (first: {first_call:.3f}s, cached: {second_call:.3f}s)"
    )
except Exception as e:
    print(f"❌ TEST 3 FAILED: {e}")

# TEST 4: Fallback chain (invalid symbol)
print("\n[TEST 4] Testing error handling...")
try:
    load_market_data("INVALID_XYZ_SYMBOL", "1d", 30)
    print("❌ TEST 4 FAILED: Should have raised ValueError")
except ValueError:
    print("✅ TEST 4 PASSED: Proper error handling")
except Exception as e:
    print(f"❌ TEST 4 FAILED: Unexpected error: {e}")

print("\n" + "=" * 60)
print("PHASE 1 VALIDATION COMPLETE")
print("=" * 60 + "\n")


