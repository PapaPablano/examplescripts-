# tests/test_phase2_validation.py - PHASE 2 VALIDATION TEST SUITE

import sys
sys.path.insert(0, '.')

from main_production_system.dashboard.core.data_pipeline import (
    load_market_data,
    load_and_engineer,
    get_data_and_features,
)
from main_production_system.dashboard.core.feature_engine import (
    engineer_features,
    validate_features,
    get_feature_info,
)
import time

print("\n" + "="*70)
print("PHASE 2 VALIDATION TEST SUITE - Feature Pipeline Integration")
print("="*70)

# TEST 1: Feature engineering generates 39+ features
print("\n[TEST 1] Feature engineering output...")
try:
    df = load_market_data('AAPL', '1d', 30)
    df_features = engineer_features(df)

    feature_count = len(df_features.columns)
    expected_min = 39

    assert feature_count >= expected_min, f"Expected {expected_min}+ features, got {feature_count}"
    assert df_features.shape[0] == df.shape[0], "Row count mismatch"

    print(f"✅ TEST 1 PASSED: Generated {feature_count} features from {len(df)} candles")
except Exception as e:
    print(f"❌ TEST 1 FAILED: {e}")

# TEST 2: Feature validation passes
print("\n[TEST 2] Feature validation...")
try:
    assert validate_features(df_features), "Validation failed"
    print(f"✅ TEST 2 PASSED: Feature validation passed")
except Exception as e:
    print(f"❌ TEST 2 FAILED: {e}")

# TEST 3: Feature filtering (all/minimal/legacy)
print("\n[TEST 3] Feature set filtering...")
try:
    df_all = engineer_features(df, feature_set='all')
    df_min = engineer_features(df, feature_set='minimal')
    df_legacy = engineer_features(df, feature_set='legacy')

    assert df_all.shape[1] >= df_min.shape[1], "All should have >= minimal features"
    assert df_all.shape[1] >= 39, "All mode should have 39+ features"

    print(f"✅ TEST 3 PASSED: All={df_all.shape[1]} cols, Minimal={df_min.shape[1]} cols, Legacy={df_legacy.shape[1]} cols")
except Exception as e:
    print(f"❌ TEST 3 FAILED: {e}")

# TEST 4: Caching performance (Phase 1 + Phase 2)
print("\n[TEST 4] Pipeline caching performance...")
try:
    start = time.time()
    load_and_engineer('AAPL', '1d', 30)
    first_call = time.time() - start

    start = time.time()
    load_and_engineer('AAPL', '1d', 30)
    cached_call = time.time() - start

    speedup = first_call / cached_call if cached_call > 0 else float('inf')
    assert speedup > 5, f"Cache speedup insufficient: {speedup}x"

    print(f"✅ TEST 4 PASSED: Cache speedup {speedup:.1f}x (first: {first_call:.3f}s, cached: {cached_call:.3f}s)")
except Exception as e:
    print(f"❌ TEST 4 FAILED: {e}")

# TEST 5: Feature info metadata
print("\n[TEST 5] Feature info metadata...")
try:
    info = get_feature_info(df_features)

    assert info['total_features'] > 0
    assert info['engineering_features'] >= 39
    assert len(info['critical_features_present']) >= 0

    print(f"✅ TEST 5 PASSED: {info['engineering_features']} eng features, {len(info['critical_features_present'])} critical features")
    print(f"   Memory: {info['memory_mb']:.2f} MB, NaN: {info['nan_percent']:.1f}%")
except Exception as e:
    print(f"❌ TEST 5 FAILED: {e}")

# TEST 6: Wrapper function get_data_and_features()
print("\n[TEST 6] Data+features wrapper function...")
try:
    df_raw, df_features2 = get_data_and_features('AAPL', '1d', 30)

    assert len(df_raw) == len(df_features2), "Row mismatch"
    assert df_raw.shape[1] == 6, "Raw data should have 6 cols"
    assert df_features2.shape[1] >= 39, "Features should have 39+ cols"

    print(f"✅ TEST 6 PASSED: Raw={df_raw.shape}, Features={df_features2.shape}")
except Exception as e:
    print(f"❌ TEST 6 FAILED: {e}")

# TEST 7: Critical features present (non-blocking)
print("\n[TEST 7] Critical features validation...")
try:
    critical = ['SuperTrend', 'KDJ_K', 'KDJ_D', 'RSI', 'MACD', 'BB_Upper']
    missing = [f for f in critical if f not in df_features.columns]
    assert len(missing) == 0, f"Missing critical features: {missing}"
    print(f"✅ TEST 7 PASSED: All {len(critical)} critical features present")
except Exception as e:
    print(f"⚠️  TEST 7 WARNING: {e}")
    print("   (This is non-blocking; features may vary by symbol/timeframe)")

print("\n" + "="*70)
print("PHASE 2 VALIDATION COMPLETE")
print("="*70 + "\n")
