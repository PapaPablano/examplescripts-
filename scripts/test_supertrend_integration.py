#!/usr/bin/env python3
"""
PHASE 1: Unit Testing - SuperTrend K-Means Integration

Tests engineer_features function to verify SuperTrend columns are generated correctly.
"""

import sys
sys.path.insert(0, '.')

import pandas as pd
import numpy as np
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

from main_production_system.dashboard.core.feature_engine import engineer_features

print('='*120)
print('🧪 TESTING SUPERTREND K-MEANS INTEGRATION')
print('='*120)
print()

# ============================================================================
# CREATE TEST DATA
# ============================================================================
print('[1/4] Creating synthetic test data...')

# Generate realistic OHLCV data with trend
np.random.seed(42)
n_rows = 100
dates = pd.date_range('2025-01-01', periods=n_rows, freq='1H')

# Create price series with trend + noise
trend = np.linspace(100, 120, n_rows)
noise = np.random.randn(n_rows) * 2
prices = trend + noise

# Generate OHLC from close prices
highs = prices + np.abs(np.random.randn(n_rows) * 1.5)
lows = prices - np.abs(np.random.randn(n_rows) * 1.5)
opens = prices + np.random.randn(n_rows) * 0.5
closes = prices
volumes = np.random.randint(1000000, 5000000, n_rows)

df = pd.DataFrame({
    'Date': dates,
    'Open': opens,
    'High': highs,
    'Low': lows,
    'Close': closes,
    'Volume': volumes
})

print(f"✅ Created {len(df)} rows of test data")
print(f"   Date range: {df['Date'].min()} to {df['Date'].max()}")
print(f"   Price range: ${df['Close'].min():.2f} - ${df['Close'].max():.2f}")
print()

# ============================================================================
# ENGINEER FEATURES
# ============================================================================
print('[2/4] Engineering features with SuperTrend K-Means...')

try:
    result = engineer_features(
        df, 
        feature_set='all',
        normalize=True,
        add_lags=True
    )
    print(f"✅ Feature engineering completed")
    print(f"   Shape: {result.shape[0]} rows × {result.shape[1]} columns")
except Exception as e:
    print(f"❌ Feature engineering failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print()

# ============================================================================
# VERIFY SUPERTREND COLUMNS
# ============================================================================
print('[3/4] Verifying SuperTrend columns...')

# Expected SuperTrend-related columns
supertrend_cols = [
    'SuperTrend',           # Main trend indicator
    'st_trend_dir',         # Alias for SuperTrend
    'close_ma_20'           # Bollinger middle/SuperTrend component
]

# Check SuperTrend columns
missing_supertrend = []
for col in supertrend_cols:
    if col in result.columns:
        print(f"   ✅ {col}: PRESENT")
    else:
        print(f"   ❌ {col}: MISSING")
        missing_supertrend.append(col)

# Also check for SuperTrend K-Means specific columns
supertrend_kmeans_cols = [
    'supertrend_trend',
    'supertrend_line',
    'atr_adaptive',
    'perf_ama'
]

for col in supertrend_kmeans_cols:
    if col in result.columns:
        print(f"   ✅ {col}: PRESENT (K-Means feature)")
    else:
        print(f"   ⚠️  {col}: MISSING (may be optional)")

print()

# ============================================================================
# VERIFY MOMENTUM INDICATORS
# ============================================================================
print('[4/4] Verifying momentum, volatility, and volume indicators...')

# Momentum indicators
momentum_cols = [
    'close_rsi_14',
    'close_macd',
    'close_macd_signal',
    'close_kdj_k',
    'close_kdj_d'
]

momentum_present = []
momentum_missing = []
for col in momentum_cols:
    if col in result.columns:
        momentum_present.append(col)
        print(f"   ✅ {col}: PRESENT")
    else:
        momentum_missing.append(col)
        print(f"   ❌ {col}: MISSING")

# Volatility indicators
volatility_cols = [
    'close_bollinger_upper',
    'close_bollinger_middle',
    'close_bollinger_lower'
]

volatility_present = []
volatility_missing = []
for col in volatility_cols:
    if col in result.columns:
        volatility_present.append(col)
        print(f"   ✅ {col}: PRESENT")
    else:
        volatility_missing.append(col)
        print(f"   ❌ {col}: MISSING")

# Volume indicators
volume_cols = [
    'volume_ma_20'
]

volume_present = []
volume_missing = []
for col in volume_cols:
    if col in result.columns:
        volume_present.append(col)
        print(f"   ✅ {col}: PRESENT")
    else:
        volume_missing.append(col)
        print(f"   ❌ {col}: MISSING")

print()

# ============================================================================
# SUMMARY STATISTICS
# ============================================================================
print('='*120)
print('📊 TEST SUMMARY')
print('='*120)

print(f"\n✅ Feature Statistics:")
print(f"   Total features: {len(result.columns)}")
print(f"   Total rows: {len(result)}")
print(f"   NaN count: {result.isna().sum().sum()}")

print(f"\n✅ SuperTrend Columns:")
if missing_supertrend:
    print(f"   ❌ MISSING: {missing_supertrend}")
    print(f"   Available columns (first 20): {list(result.columns)[:20]}")
else:
    print(f"   ✅ All SuperTrend columns present")

print(f"\n✅ Momentum Indicators:")
print(f"   Present: {len(momentum_present)}/{len(momentum_cols)}")
if momentum_missing:
    print(f"   Missing: {momentum_missing}")

print(f"\n✅ Volatility Indicators:")
print(f"   Present: {len(volatility_present)}/{len(volatility_cols)}")
if volatility_missing:
    print(f"   Missing: {volatility_missing}")

print(f"\n✅ Volume Indicators:")
print(f"   Present: {len(volume_present)}/{len(volume_cols)}")
if volume_missing:
    print(f"   Missing: {volume_missing}")

# ============================================================================
# FINAL TEST RESULT
# ============================================================================
print()
print('='*120)

# Determine pass/fail
critical_missing = (
    missing_supertrend + 
    momentum_missing + 
    volatility_missing + 
    volume_missing
)

if critical_missing:
    print('❌ TEST FAILED')
    print(f'   Missing critical columns: {critical_missing}')
    print()
    print('Available columns:')
    for i, col in enumerate(result.columns, 1):
        print(f'   {i:3d}. {col}')
    sys.exit(1)
else:
    print('✅ ALL TESTS PASSED')
    print()
    print('   ✓ SuperTrend columns: PRESENT')
    print(f'   ✓ Momentum indicators: {len(momentum_present)}/{len(momentum_cols)}')
    print(f'   ✓ Volatility indicators: {len(volatility_present)}/{len(volatility_cols)}')
    print(f'   ✓ Volume indicators: {len(volume_present)}/{len(volume_cols)}')
    print(f'   ✓ Feature count: {len(result.columns)}')
    print(f'   ✓ NaN count: {result.isna().sum().sum()}')

print('='*120)
print()
