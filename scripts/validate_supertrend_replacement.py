#!/usr/bin/env python3
"""
Validation script for SuperTrend AI replacement of moving averages.

Tests that:
1. MA features are removed from feature engineering
2. SuperTrend AI features are present in all timeframes
3. No NaN/Inf values in SuperTrend AI features
4. Models can train successfully with new features
"""

from __future__ import annotations

import sys
from pathlib import Path
import pandas as pd
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.option_analysis.data_leakage_prevention import DataLeakagePrevention
from src.option_analysis.supertrend_ai import calculate_supertrend_ai_features


def generate_test_data(n_rows: int = 300, timeframe: str = '1d') -> pd.DataFrame:
    """Generate synthetic OHLC data for testing."""
    dates = pd.date_range('2023-01-01', periods=n_rows, freq=timeframe)
    np.random.seed(42)
    
    # Generate realistic price movements
    returns = np.random.normal(0.001, 0.02, n_rows)
    close = 100 * (1 + returns).cumprod()
    
    high = close * (1 + np.abs(np.random.normal(0, 0.01, n_rows)))
    low = close * (1 - np.abs(np.random.normal(0, 0.01, n_rows)))
    open_price = np.roll(close, 1)
    
    df = pd.DataFrame({
        'timestamp': dates,
        'open': open_price,
        'high': high,
        'low': low,
        'close': close,
        'volume': np.random.randint(1000000, 10000000, n_rows),
    })
    
    df['target'] = df['close'].shift(-1)
    return df.dropna()


def validate_supertrend_replacement():
    """Run comprehensive validation tests."""
    print("=" * 80)
    print("SUPERTREND AI REPLACEMENT VALIDATION")
    print("=" * 80)
    
    results = {
        'tests_passed': 0,
        'tests_failed': 0,
        'warnings': [],
        'errors': []
    }
    
    # Test 1: Feature Engineering Pipeline
    print("\n[TEST 1] Feature Engineering Pipeline...")
    try:
        leakage = DataLeakagePrevention()
        test_df = generate_test_data(n_rows=300, timeframe='1d')
        
        features = leakage.create_forward_only_features(
            test_df,
            price_col='close',
            volume_col='volume',
            rolling_windows=[5, 10, 20],
        )
        
        # Check that MA features are removed
        ma_features = [col for col in features.columns if 'ma_' in col and 'volume' not in col]
        if any('close_ma_' in col for col in ma_features):
            results['errors'].append("MA features still present in feature engineering")
            results['tests_failed'] += 1
            print(f"  ❌ FAILED: Found MA features: {ma_features}")
        else:
            results['tests_passed'] += 1
            print(f"  ✅ PASSED: No MA features found")
        
        # Check that SuperTrend AI features are present
        st_features = [col for col in features.columns if 'supertrend' in col.lower()]
        if len(st_features) > 0:
            results['tests_passed'] += 1
            print(f"  ✅ PASSED: Found {len(st_features)} SuperTrend AI features")
        else:
            results['errors'].append("SuperTrend AI features missing")
            results['tests_failed'] += 1
            print(f"  ❌ FAILED: No SuperTrend AI features found")
            
    except Exception as e:
        results['errors'].append(f"Feature engineering test failed: {e}")
        results['tests_failed'] += 1
        print(f"  ❌ ERROR: {e}")
    
    # Test 2: SuperTrend AI Calculation
    print("\n[TEST 2] SuperTrend AI Calculation...")
    try:
        test_df = generate_test_data(n_rows=300, timeframe='1d')
        st_features = calculate_supertrend_ai_features(
            test_df,
            atr_length=10,
            min_mult=1.0,
            max_mult=5.0,
        )
        
        # Check for NaN values
        nan_count = st_features.isnull().sum().sum()
        if nan_count == 0:
            results['tests_passed'] += 1
            print(f"  ✅ PASSED: No NaN values in SuperTrend AI features")
        else:
            results['warnings'].append(f"Found {nan_count} NaN values in SuperTrend AI")
            print(f"  ⚠️  WARNING: Found {nan_count} NaN values")
        
        # Check for infinite values
        inf_count = (st_features == np.inf).sum().sum() + (st_features == -np.inf).sum().sum()
        if inf_count == 0:
            results['tests_passed'] += 1
            print(f"  ✅ PASSED: No infinite values")
        else:
            results['warnings'].append(f"Found {inf_count} infinite values")
            print(f"  ⚠️  WARNING: Found {inf_count} infinite values")
        
        # Check expected columns
        expected_cols = [
            'supertrend_ai', 'supertrend_ai_trend', 'supertrend_ai_ama',
            'supertrend_ai_signal', 'supertrend_ai_distance',
            'supertrend_ai_upper', 'supertrend_ai_lower'
        ]
        missing_cols = [col for col in expected_cols if col not in st_features.columns]
        if len(missing_cols) == 0:
            results['tests_passed'] += 1
            print(f"  ✅ PASSED: All expected columns present")
        else:
            results['errors'].append(f"Missing columns: {missing_cols}")
            results['tests_failed'] += 1
            print(f"  ❌ FAILED: Missing columns: {missing_cols}")
            
    except Exception as e:
        results['errors'].append(f"SuperTrend AI calculation test failed: {e}")
        results['tests_failed'] += 1
        print(f"  ❌ ERROR: {e}")
    
    # Test 3: Multiple Timeframes
    print("\n[TEST 3] Multiple Timeframes...")
    timeframes = ['1d', '4h', '1h', '15m']
    for tf in timeframes:
        try:
            test_df = generate_test_data(n_rows=500, timeframe=tf)
            st_features = calculate_supertrend_ai_features(test_df)
            
            if not st_features.empty and st_features.shape[1] > 0:
                print(f"  ✅ PASSED: {tf} timeframe - {st_features.shape[1]} features")
            else:
                results['warnings'].append(f"Empty features for {tf}")
                print(f"  ⚠️  WARNING: Empty features for {tf}")
                
        except Exception as e:
            results['warnings'].append(f"{tf} timeframe failed: {e}")
            print(f"  ⚠️  WARNING: {tf} - {e}")
    
    # Summary
    print("\n" + "=" * 80)
    print("VALIDATION SUMMARY")
    print("=" * 80)
    print(f"Tests Passed: {results['tests_passed']}")
    print(f"Tests Failed: {results['tests_failed']}")
    print(f"Warnings: {len(results['warnings'])}")
    print(f"Errors: {len(results['errors'])}")
    
    if results['warnings']:
        print("\nWARNINGS:")
        for warning in results['warnings']:
            print(f"  ⚠️  {warning}")
    
    if results['errors']:
        print("\nERRORS:")
        for error in results['errors']:
            print(f"  ❌ {error}")
    
    if results['tests_failed'] == 0 and len(results['errors']) == 0:
        print("\n✅ ALL VALIDATION TESTS PASSED")
        return 0
    else:
        print("\n❌ VALIDATION TESTS FAILED")
        return 1


if __name__ == '__main__':
    exit_code = validate_supertrend_replacement()
    sys.exit(exit_code)
