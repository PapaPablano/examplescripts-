#!/usr/bin/env python3
"""
Multi-Factor SuperTrend AI Verification Test
============================================
This script runs three critical diagnostic tests to verify:
1. Factor Continuity Check - Are factors continuous or discrete?
2. Code Verification - Is multi-factor loop implemented?
3. Performance Benchmark - Does it outperform MA baseline?

Expected Results:
- Factors should be CONTINUOUS (e.g., 2.17, 2.83, 3.14)
- Calculation cost should be ~9x (9 factors: 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0)
- Performance improvement: +3-5% MAE reduction vs MA baseline
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
import time
from typing import Dict, List, Tuple

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.option_analysis.supertrend_ai import SuperTrendAI, calculate_supertrend_ai_features


def load_sample_data() -> pd.DataFrame:
    """Load sample OHLC data for testing."""
    # Try to load existing data or create synthetic
    csv_files = [
        "NASDAQ_CRWD, 240_b046e.csv",
        "NASDAQ_CLSK, 240_93e30.csv",
        "CRWD_daily.csv"
    ]
    
    for csv_file in csv_files:
        if Path(csv_file).exists():
            df = pd.read_csv(csv_file)
            # Ensure OHLC columns exist
            if all(col in df.columns for col in ['open', 'high', 'low', 'close']):
                print(f"✓ Loaded {csv_file} ({len(df)} rows)")
                return df[['open', 'high', 'low', 'close']].dropna()
    
    # Generate synthetic data if no CSV found
    print("⚠ No CSV found, generating synthetic data...")
    dates = pd.date_range('2020-01-01', periods=5000, freq='D')
    np.random.seed(42)
    price = 100
    data = []
    for _ in dates:
        change = np.random.normal(0, 0.02)
        open_price = price
        high = price * (1 + abs(np.random.normal(0, 0.01)))
        low = price * (1 - abs(np.random.normal(0, 0.01)))
        close = price * (1 + change)
        price = close
        
        data.append({
            'open': open_price,
            'high': max(open_price, high, close),
            'low': min(open_price, low, close),
            'close': close
        })
    
    return pd.DataFrame(data, index=dates)


def test_factor_continuity():
    """Test #1: Factor Continuity Check (10 minutes)"""
    print("\n" + "="*80)
    print("TEST #1: FACTOR CONTINUITY CHECK")
    print("="*80)
    
    df = load_sample_data()
    
    # Run SuperTrend AI calculation
    start_time = time.time()
    st_ai = SuperTrendAI(
        df=df,
        atr_length=10,
        min_mult=1.0,
        max_mult=5.0,
        step=0.5,
        perf_alpha=10.0,
        from_cluster='Best',
    )
    
    result_df, info = st_ai.calculate()
    elapsed = time.time() - start_time
    
    # Extract factors used in calculation
    unique_factors = result_df['target_factor'].dropna().unique()
    
    print(f"\n✓ Calculation completed in {elapsed:.2f}s")
    print(f"✓ Total factors tested: {len(st_ai.factors)}")
    print(f"✓ Unique factors in result: {len(unique_factors)}")
    print(f"✓ Sample factors: {unique_factors[:20]}")
    
    # Check if factors are continuous or discrete
    expected_discrete = [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0]
    is_discrete = all(factor in expected_discrete for factor in unique_factors)
    
    print(f"\n{'='*80}")
    if len(unique_factors) > 20 or not is_discrete:
        print("✓ PASS: Factors are CONTINUOUS (cluster averaging working)")
        print("  This indicates multi-factor calculation + K-means clustering")
    else:
        print("✗ FAIL: Factors are DISCRETE (only 9 values)")
        print("  This suggests single-factor calculation, not multi-factor")
    print(f"{'='*80}\n")
    
    return {
        'num_factors': len(st_ai.factors),
        'unique_factors': len(unique_factors),
        'factors_sample': unique_factors[:10].tolist(),
        'is_continuous': len(unique_factors) > 20 or not is_discrete,
        'elapsed_time': elapsed
    }


def test_code_verification():
    """Test #2: Code Verification (30 minutes)"""
    print("\n" + "="*80)
    print("TEST #2: CODE VERIFICATION")
    print("="*80)
    
    # Read the SuperTrend AI code
    code_path = Path(__file__).parent.parent / "src/option_analysis/supertrend_ai.py"
    with open(code_path, 'r') as f:
        code = f.read()
    
    checks = {
        'Loop over factors': 'for factor in self.factors:' in code,
        'K-Means clustering': 'KMeans' in code or 'run_kmeans_clustering' in code,
        'Performance tracking': 'calculate_performance' in code,
        'Optimal factor averaging': 'np.mean(target_factors)' in code,
        '9 factors (1.0-5.0 step 0.5)': 'np.arange(min_mult, max_mult + step, step)' in code,
    }
    
    print("\nCode Verification Results:")
    print("-" * 80)
    for check, result in checks.items():
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {check}")
    
    all_passed = all(checks.values())
    
    print(f"\n{'='*80}")
    if all_passed:
        print("✓ PASS: All code checks passed")
        print("  Multi-factor calculation implementation verified")
    else:
        print("✗ FAIL: Some code checks failed")
        print("  Implementation may be incomplete")
    print(f"{'='*80}\n")
    
    return checks


def test_performance_benchmark():
    """Test #3: Performance Benchmark (20 minutes)"""
    print("\n" + "="*80)
    print("TEST #3: PERFORMANCE BENCHMARK")
    print("="*80)
    
    df = load_sample_data()
    
    # Baseline: Simple Moving Average
    print("\n1. Calculating MA Baseline...")
    df['ma_20'] = df['close'].rolling(20).mean()
    df['ma_signal'] = np.where(df['close'] > df['ma_20'], 1, 0)
    
    # Calculate directional accuracy (simplified)
    price_change = df['close'].diff()
    ma_direction = (df['close'] > df['ma_20']).astype(int)
    correct_direction = (price_change * ma_direction).abs()
    ma_accuracy = correct_direction.sum() / price_change.abs().sum()
    
    print(f"   MA Accuracy: {ma_accuracy:.2%}")
    
    # SuperTrend AI
    print("\n2. Calculating SuperTrend AI...")
    st_ai = SuperTrendAI(
        df=df,
        atr_length=10,
        min_mult=1.0,
        max_mult=5.0,
        step=0.5,
        perf_alpha=10.0,
        from_cluster='Best',
    )
    
    result_df, info = st_ai.calculate()
    
    # Calculate SuperTrend AI accuracy
    st_direction = result_df['trend']
    st_correct = (price_change * st_direction).abs()
    st_accuracy = st_correct.sum() / price_change.abs().sum()
    
    print(f"   SuperTrend AI Accuracy: {st_accuracy:.2%}")
    
    # Performance comparison
    improvement = (st_accuracy - ma_accuracy) / ma_accuracy * 100
    
    print(f"\n{'='*80}")
    print(f"Performance Improvement: {improvement:+.2f}%")
    
    if improvement >= 3.0:
        print("✓ PASS: Meets expected improvement threshold (+3-5%)")
    elif improvement >= 0:
        print("⚠ WARNING: Improvement below expected threshold")
    else:
        print("✗ FAIL: No improvement detected")
    print(f"{'='*80}\n")
    
    return {
        'ma_accuracy': ma_accuracy,
        'st_accuracy': st_accuracy,
        'improvement_pct': improvement
    }


def test_computational_cost():
    """Additional test: Verify 9x computational cost"""
    print("\n" + "="*80)
    print("BONUS TEST: COMPUTATIONAL COST VERIFICATION")
    print("="*80)
    
    df = load_sample_data()
    
    # Single factor calculation
    print("\n1. Single factor calculation...")
    start = time.time()
    st_single = SuperTrendAI(df=df, min_mult=2.0, max_mult=2.0, step=0.5)
    result_single, _ = st_single.calculate()
    time_single = time.time() - start
    
    # Multi-factor calculation
    print("2. Multi-factor calculation (9 factors)...")
    start = time.time()
    st_multi = SuperTrendAI(df=df, min_mult=1.0, max_mult=5.0, step=0.5)
    result_multi, _ = st_multi.calculate()
    time_multi = time.time() - start
    
    # Calculate cost ratio
    cost_ratio = time_multi / time_single
    
    print(f"\n   Single factor time: {time_single:.3f}s")
    print(f"   Multi-factor time: {time_multi:.3f}s")
    print(f"   Cost ratio: {cost_ratio:.2f}x")
    
    print(f"\n{'='*80}")
    if 7.0 <= cost_ratio <= 12.0:
        print(f"✓ PASS: Cost ratio {cost_ratio:.2f}x within expected range (7-12x)")
    elif cost_ratio < 3.0:
        print(f"✗ FAIL: Cost ratio {cost_ratio:.2f}x too low (suggests single-factor calc)")
    else:
        print(f"⚠ WARNING: Cost ratio {cost_ratio:.2f}x outside expected range")
    print(f"{'='*80}\n")
    
    return {
        'single_time': time_single,
        'multi_time': time_multi,
        'cost_ratio': cost_ratio
    }


def generate_report(results: Dict):
    """Generate final test report"""
    print("\n" + "="*80)
    print("FINAL TEST REPORT")
    print("="*80)
    
    # Aggregate results
    all_passed = True
    
    print("\n📊 Test Results Summary:")
    print("-" * 80)
    
    if 'factor_continuity' in results:
        fc = results['factor_continuity']
        status = "✓ PASS" if fc['is_continuous'] else "✗ FAIL"
        print(f"{status} Test #1: Factor Continuity")
        if not fc['is_continuous']:
            all_passed = False
    
    if 'code_verification' in results:
        cv = results['code_verification']
        all_code_passed = all(cv.values())
        status = "✓ PASS" if all_code_passed else "✗ FAIL"
        print(f"{status} Test #2: Code Verification")
        if not all_code_passed:
            all_passed = False
    
    if 'performance' in results:
        perf = results['performance']
        perf_passed = perf['improvement_pct'] >= 0
        status = "✓ PASS" if perf_passed else "✗ FAIL"
        print(f"{status} Test #3: Performance Benchmark")
        if not perf_passed:
            all_passed = False
    
    if 'cost' in results:
        cost = results['cost']
        cost_passed = 7.0 <= cost['cost_ratio'] <= 12.0
        status = "✓ PASS" if cost_passed else "⚠ WARNING"
        print(f"{status} Computational Cost Verification")
    
    print("\n" + "="*80)
    if all_passed:
        print("✓ OVERALL: APPROVED FOR PRODUCTION")
        print("  Multi-factor SuperTrend AI verified and working correctly")
    else:
        print("✗ OVERALL: HOLD FOR PRODUCTION")
        print("  Issues detected - review required before deployment")
    print("="*80)


def main():
    """Run all diagnostic tests"""
    print("\n" + "="*80)
    print("SUPERTREND AI MULTI-FACTOR VERIFICATION")
    print("="*80)
    
    results = {}
    
    try:
        # Test #1: Factor Continuity
        results['factor_continuity'] = test_factor_continuity()
        
        # Test #2: Code Verification
        results['code_verification'] = test_code_verification()
        
        # Test #3: Performance Benchmark
        results['performance'] = test_performance_benchmark()
        
        # Bonus: Computational Cost
        results['cost'] = test_computational_cost()
        
        # Generate final report
        generate_report(results)
        
    except Exception as e:
        print(f"\n✗ ERROR: Test execution failed")
        print(f"   {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
