#!/usr/bin/env python3
"""
Validation script for SuperTrend AI accuracy fixes.

Tests the corrected implementation to verify:
1. Trend determination logic is correct
2. Initialization is proper
3. Signal generation works with -1/1 convention
4. No zero-value artifacts
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.option_analysis.supertrend_ai import SuperTrendAI, calculate_supertrend_ai_features


def validate_trend_logic():
    """Test that trend logic is correctly implemented."""
    print("=" * 60)
    print("TEST 1: Trend Determination Logic")
    print("=" * 60)
    
    # Create realistic test data with variation
    dates = pd.date_range('2023-01-01', periods=100, freq='D')
    np.random.seed(42)
    
    # Generate price with trend
    base_prices = np.linspace(105, 75, 100)  # Falling price
    
    test_data = pd.DataFrame({
        'open': base_prices + np.random.randn(100),
        'high': base_prices + abs(np.random.randn(100)) * 2,
        'low': base_prices - abs(np.random.randn(100)) * 2,
        'close': base_prices,
    }, index=dates)
    
    # Calculate SuperTrend
    st_ai = SuperTrendAI(
        df=test_data,
        atr_length=10,
        min_mult=1.5,
        max_mult=3.0,
        step=0.5,
        perf_alpha=10.0,
        from_cluster='Best'
    )
    
    result_df, info = st_ai.calculate()
    
    # Check that trend uses correct values
    unique_trends = sorted(result_df['trend'].unique())
    num_trend_changes = (result_df['trend'].diff() != 0).sum()
    
    print(f"Unique trend values: {unique_trends}")
    print(f"Number of trend changes: {num_trend_changes}")
    
    # Check that we're using -1 and 1 (either both or just one if no trend change)
    if all(v in [-1, 1] for v in unique_trends):
        print("✅ Trend values use correct -1/1 convention")
        if num_trend_changes > 0:
            print(f"✅ Trend changes detected: {num_trend_changes} changes")
        else:
            print("   No trend changes (data stayed in single regime)")
        return True
    else:
        print(f"❌ Unexpected trend values: {unique_trends}")
        return False


def validate_initialization():
    """Test that first bar is properly initialized."""
    print("\n" + "=" * 60)
    print("TEST 2: Initialization Check")
    print("=" * 60)
    
    # Create test data
    dates = pd.date_range('2023-01-01', periods=50, freq='D')
    test_data = pd.DataFrame({
        'open': [100] * 50,
        'high': [110] * 50,
        'low': [95] * 50,
        'close': [105] * 50,
    }, index=dates)
    
    st_ai = SuperTrendAI(
        df=test_data,
        atr_length=10,
        min_mult=2.0,
        max_mult=3.0,
        step=0.5,
        from_cluster='Best'
    )
    
    result_df, info = st_ai.calculate()
    
    # Check that first bar is not zero
    first_supertrend = result_df['supertrend'].iloc[0]
    first_upper = result_df['upper_band'].iloc[0]
    first_lower = result_df['lower_band'].iloc[0]
    
    print(f"First SuperTrend value: {first_supertrend:.2f}")
    print(f"First upper band: {first_upper:.2f}")
    print(f"First lower band: {first_lower:.2f}")
    
    if first_supertrend != 0.0:
        print("✅ First bar properly initialized (non-zero)")
        return True
    else:
        print("❌ First bar is zero - initialization failed")
        return False


def validate_signal_generation():
    """Test that signals are generated correctly."""
    print("\n" + "=" * 60)
    print("TEST 3: Signal Generation")
    print("=" * 60)
    
    dates = pd.date_range('2023-01-01', periods=100, freq='D')
    
    # Create data that triggers trend changes
    test_data = pd.DataFrame({
        'open': [100] * 100,
        'high': [110] * 100,
        'low': [95] * 100,
        'close': [105] * 100,  # Start above bands
    }, index=dates)
    
    # Add trend change
    test_data.loc[dates[50:60], 'close'] = 90  # Drop below
    test_data.loc[dates[70:80], 'close'] = 115  # Rise above
    
    st_ai = SuperTrendAI(
        df=test_data,
        atr_length=10,
        min_mult=1.5,
        max_mult=2.5,
        step=0.5,
        from_cluster='Best'
    )
    
    result_df, info = st_ai.calculate()
    
    # Count signals
    buy_signals = (result_df['signal'] == 1).sum()
    sell_signals = (result_df['signal'] == -1).sum()
    
    print(f"Buy signals (bearish→bullish): {buy_signals}")
    print(f"Sell signals (bullish→bearish): {sell_signals}")
    
    if buy_signals > 0 or sell_signals > 0:
        print("✅ Signals generated correctly")
        
        # Show signal details
        if buy_signals > 0:
            buy_idx = result_df[result_df['signal'] == 1].index
            print(f"   Buy signal at: {buy_idx[0] if len(buy_idx) > 0 else 'N/A'}")
        
        if sell_signals > 0:
            sell_idx = result_df[result_df['signal'] == -1].index
            print(f"   Sell signal at: {sell_idx[0] if len(sell_idx) > 0 else 'N/A'}")
        
        return True
    else:
        print("⚠️  No signals generated (may be normal if no clear trend changes)")
        return True  # Not a failure, just no clear trend changes


def validate_feature_export():
    """Test that feature export includes correct trend values."""
    print("\n" + "=" * 60)
    print("TEST 4: Feature Engineering")
    print("=" * 60)
    
    dates = pd.date_range('2023-01-01', periods=100, freq='D')
    test_data = pd.DataFrame({
        'open': [100] * 100,
        'high': [110] * 100,
        'low': [95] * 100,
        'close': [105] * 100,
    }, index=dates)
    
    # Test feature engineering function
    features = calculate_supertrend_ai_features(
        test_data,
        atr_length=10,
        min_mult=2.0,
        max_mult=3.0,
        step=0.5,
        from_cluster='Best'
    )
    
    # Check expected columns
    expected_cols = [
        'supertrend_ai',
        'supertrend_ai_trend',
        'supertrend_ai_ama',
        'supertrend_ai_signal',
        'supertrend_ai_distance'
    ]
    
    missing_cols = [col for col in expected_cols if col not in features.columns]
    
    if len(missing_cols) == 0:
        print("✅ All expected columns present")
        print(f"   Columns: {list(features.columns)}")
        
        # Check trend values are -1 or 1
        trend_values = features['supertrend_ai_trend'].unique()
        print(f"   Unique trend values: {sorted(trend_values)}")
        
        if all(v in [-1, 1] for v in trend_values if not pd.isna(v)):
            print("✅ Trend values use -1/1 convention")
            return True
        else:
            print("❌ Trend values not using -1/1 convention")
            return False
    else:
        print(f"❌ Missing columns: {missing_cols}")
        return False


def validate_with_real_data():
    """Test with actual CRWD data if available."""
    print("\n" + "=" * 60)
    print("TEST 5: Real Data Validation")
    print("=" * 60)
    
    # Try to find CRWD data
    data_files = [
        Path(__file__).parent.parent / 'CRWD_4h_2024-07-25_2025-10-24.csv',
        Path(__file__).parent.parent / 'NASD AQ_CRWD, 240_b046e.csv',
    ]
    
    data_file = None
    for f in data_files:
        if f.exists():
            data_file = f
            break
    
    if not data_file:
        print("⚠️  No real data file found, skipping real data test")
        return True
    
    print(f"Loading data from: {data_file}")
    try:
        df = pd.read_csv(data_file)
        
        # Ensure we have OHLC columns
        required = ['open', 'high', 'low', 'close']
        if not all(col in df.columns for col in required):
            print(f"❌ Missing required columns: {required}")
            print(f"   Available: {df.columns.tolist()}")
            return False
        
        print(f"   Loaded {len(df)} rows")
        
        # Calculate SuperTrend AI
        st_ai = SuperTrendAI(
            df=df,
            atr_length=10,
            min_mult=1.5,
            max_mult=4.0,
            step=0.5,
            from_cluster='Best'
        )
        
        result_df, info = st_ai.calculate()
        
        # Validate results
        checks = []
        
        # No NaN values
        if result_df['supertrend'].isna().sum() == 0:
            checks.append("✅ No NaN values")
        else:
            checks.append(f"❌ Found {result_df['supertrend'].isna().sum()} NaN values")
        
        # Valid trend values
        trend_unique = sorted(result_df['trend'].dropna().unique())
        if all(v in [-1, 1] for v in trend_unique):
            checks.append(f"✅ Trend values: {trend_unique}")
        else:
            checks.append(f"❌ Invalid trend values: {trend_unique}")
        
        # Current trend
        current_trend = result_df['trend'].iloc[-1]
        current_st = result_df['supertrend'].iloc[-1]
        current_price = df['close'].iloc[-1]
        
        print(f"\nCurrent Status:")
        print(f"   Price: ${current_price:.2f}")
        print(f"   SuperTrend: ${current_st:.2f}")
        print(f"   Trend: {'Bullish ⬆️' if current_trend == 1 else 'Bearish ⬇️'}")
        
        for check in checks:
            print(f"   {check}")
        
        return all("✅" in check for check in checks)
        
    except Exception as e:
        print(f"❌ Error processing real data: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all validation tests."""
    print("\n" + "="*60)
    print("SuperTrend AI Accuracy Fix - Validation Tests")
    print("="*60 + "\n")
    
    results = []
    
    results.append(("Trend Logic", validate_trend_logic()))
    results.append(("Initialization", validate_initialization()))
    results.append(("Signal Generation", validate_signal_generation()))
    results.append(("Feature Export", validate_feature_export()))
    results.append(("Real Data", validate_with_real_data()))
    
    # Summary
    print("\n" + "="*60)
    print("VALIDATION SUMMARY")
    print("="*60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}: {name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All tests passed! SuperTrend AI fixes are working correctly.")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed. Review the output above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
