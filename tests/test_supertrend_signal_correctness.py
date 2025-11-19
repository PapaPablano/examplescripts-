#!/usr/bin/env python3
"""
Test SuperTrend AI Signal Correctness
Validates that the SuperTrend AI implementation correctly generates signals
and trend directions according to standard SuperTrend indicator logic.
"""

import pandas as pd
import numpy as np
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from src.option_analysis.supertrend_ai import SuperTrendAI


def create_test_data_with_known_trends():
    """Create test data with known trend patterns for validation."""
    np.random.seed(42)
    
    # Create 200 bars of data with clear trend patterns
    data = []
    base_price = 100
    
    # Period 1: Uptrend (price should be above SuperTrend)
    for i in range(50):
        price = base_price + i * 0.5 + np.random.normal(0, 0.2)
        data.append({
            'timestamp': pd.Timestamp.now() - pd.Timedelta(days=200-i),
            'open': price - 0.1,
            'high': price + 0.2,
            'low': price - 0.2,
            'close': price,
            'volume': 1000
        })
    
    # Period 2: Downtrend (price should be below SuperTrend)
    for i in range(50):
        price = base_price + 25 - i * 0.5 + np.random.normal(0, 0.2)
        data.append({
            'timestamp': pd.Timestamp.now() - pd.Timedelta(days=150-i),
            'open': price + 0.1,
            'high': price + 0.2,
            'low': price - 0.2,
            'close': price,
            'volume': 1000
        })
    
    # Period 3: Sideways (mixed signals)
    for i in range(50):
        price = base_price + np.sin(i * 0.2) * 2 + np.random.normal(0, 0.3)
        data.append({
            'timestamp': pd.Timestamp.now() - pd.Timedelta(days=100-i),
            'open': price - 0.1,
            'high': price + 0.2,
            'low': price - 0.2,
            'close': price,
            'volume': 1000
        })
    
    # Period 4: Strong uptrend (clear bullish signals)
    for i in range(50):
        price = base_price - 10 + i * 0.8 + np.random.normal(0, 0.1)
        data.append({
            'timestamp': pd.Timestamp.now() - pd.Timedelta(days=50-i),
            'open': price - 0.05,
            'high': price + 0.1,
            'low': price - 0.1,
            'close': price,
            'volume': 1000
        })
    
    return pd.DataFrame(data)


def test_trend_direction_logic():
    """Test that trend direction correctly reflects price position relative to SuperTrend."""
    print("🧪 Testing Trend Direction Logic...")
    
    df = create_test_data_with_known_trends()
    
    # Initialize SuperTrend AI
    st_ai = SuperTrendAI(
        df=df,
        atr_length=10,
        min_mult=1.0,
        max_mult=3.0,
        step=0.5,
        perf_alpha=0.1,
        from_cluster='Best'
    )
    
    # Calculate
    result_df, info = st_ai.calculate()
    
    # Test trend direction logic
    errors = []
    
    for i in range(1, len(result_df)):
        close = result_df['close'].iloc[i]
        supertrend = result_df['supertrend'].iloc[i]
        trend = result_df['trend'].iloc[i]
        
        # When trend = 1 (bullish), SuperTrend should be below price
        if trend == 1:
            if supertrend >= close:
                errors.append(f"Row {i}: Bullish trend but SuperTrend ({supertrend:.2f}) >= close ({close:.2f})")
        
        # When trend = -1 (bearish), SuperTrend should be above price
        elif trend == -1:
            if supertrend <= close:
                errors.append(f"Row {i}: Bearish trend but SuperTrend ({supertrend:.2f}) <= close ({close:.2f})")
    
    if errors:
        print(f"❌ Found {len(errors)} trend direction errors:")
        for error in errors[:5]:  # Show first 5 errors
            print(f"   {error}")
        if len(errors) > 5:
            print(f"   ... and {len(errors) - 5} more errors")
        return False
    else:
        print("✅ Trend direction logic is correct")
        return True


def test_signal_timing():
    """Test that buy/sell signals occur at correct trend transitions."""
    print("🧪 Testing Signal Timing...")
    
    df = create_test_data_with_known_trends()
    
    # Initialize SuperTrend AI
    st_ai = SuperTrendAI(
        df=df,
        atr_length=10,
        min_mult=1.0,
        max_mult=3.0,
        step=0.5,
        perf_alpha=0.1,
        from_cluster='Best'
    )
    
    # Calculate
    result_df, info = st_ai.calculate()
    
    # Find all signals
    signals = result_df[result_df['signal'] != 0].copy()
    
    if len(signals) == 0:
        print("⚠️  No signals generated - may need different parameters")
        return True
    
    errors = []
    
    for idx, row in signals.iterrows():
        signal = row['signal']
        trend = row['trend']
        close = row['close']
        supertrend = row['supertrend']
        
        # Buy signal (1) should occur when trend = 1 (bullish)
        if signal == 1:
            if trend != 1:
                errors.append(f"Buy signal at row {idx} but trend = {trend} (should be 1)")
            if supertrend >= close:
                errors.append(f"Buy signal at row {idx} but SuperTrend ({supertrend:.2f}) >= close ({close:.2f})")
        
        # Sell signal (-1) should occur when trend = -1 (bearish)
        elif signal == -1:
            if trend != -1:
                errors.append(f"Sell signal at row {idx} but trend = {trend} (should be -1)")
            if supertrend <= close:
                errors.append(f"Sell signal at row {idx} but SuperTrend ({supertrend:.2f}) <= close ({close:.2f})")
    
    if errors:
        print(f"❌ Found {len(errors)} signal timing errors:")
        for error in errors[:5]:  # Show first 5 errors
            print(f"   {error}")
        if len(errors) > 5:
            print(f"   ... and {len(errors) - 5} more errors")
        return False
    else:
        print(f"✅ Signal timing is correct ({len(signals)} signals validated)")
        return True


def test_against_original_reference():
    """Test that our implementation matches the original reference logic."""
    print("🧪 Testing Against Original Reference...")
    
    # Create simple test data
    df = pd.DataFrame({
        'open': [100, 101, 102, 103, 104, 105, 104, 103, 102, 101],
        'high': [100.5, 101.5, 102.5, 103.5, 104.5, 105.5, 104.5, 103.5, 102.5, 101.5],
        'low': [99.5, 100.5, 101.5, 102.5, 103.5, 104.5, 103.5, 102.5, 101.5, 100.5],
        'close': [100, 101, 102, 103, 104, 105, 104, 103, 102, 101],
        'volume': [1000] * 10
    })
    
    # Initialize SuperTrend AI
    st_ai = SuperTrendAI(
        df=df,
        atr_length=3,
        min_mult=1.0,
        max_mult=2.0,
        step=0.5,
        perf_alpha=0.1,
        from_cluster='Best'
    )
    
    # Calculate
    result_df, info = st_ai.calculate()
    
    # Test that trend logic matches original reference
    # Original: close > final_upper = 1 (bullish), close < final_lower = 0 (bearish)
    # Our implementation: close > final_upper = 1 (bullish), close < final_lower = -1 (bearish)
    
    errors = []
    for i in range(1, len(result_df)):
        close = result_df['close'].iloc[i]
        upper = result_df['upper_band'].iloc[i]
        lower = result_df['lower_band'].iloc[i]
        trend = result_df['trend'].iloc[i]
        
        # Test bullish condition (close > upper)
        if close > upper:
            if trend != 1:
                errors.append(f"Row {i}: close ({close:.2f}) > upper ({upper:.2f}) but trend = {trend} (should be 1)")
        
        # Test bearish condition (close < lower)
        elif close < lower:
            if trend != -1:
                errors.append(f"Row {i}: close ({close:.2f}) < lower ({lower:.2f}) but trend = {trend} (should be -1)")
    
    if errors:
        print(f"❌ Found {len(errors)} reference logic errors:")
        for error in errors[:5]:
            print(f"   {error}")
        return False
    else:
        print("✅ Implementation matches original reference logic")
        return True


def test_charting_color_logic():
    """Test that charting colors would match trend direction."""
    print("🧪 Testing Charting Color Logic...")
    
    df = create_test_data_with_known_trends()
    
    # Initialize SuperTrend AI
    st_ai = SuperTrendAI(
        df=df,
        atr_length=10,
        min_mult=1.0,
        max_mult=3.0,
        step=0.5,
        perf_alpha=0.1,
        from_cluster='Best'
    )
    
    # Calculate
    result_df, info = st_ai.calculate()
    
    # Test color logic (green=bullish, red=bearish)
    errors = []
    
    for i in range(len(result_df)):
        trend = result_df['trend'].iloc[i]
        close = result_df['close'].iloc[i]
        supertrend = result_df['supertrend'].iloc[i]
        
        # Bullish trend (1) should have SuperTrend below price (green line)
        if trend == 1:
            if supertrend >= close:
                errors.append(f"Row {i}: Bullish trend but SuperTrend ({supertrend:.2f}) >= close ({close:.2f}) - should be green line below price")
        
        # Bearish trend (-1) should have SuperTrend above price (red line)
        elif trend == -1:
            if supertrend <= close:
                errors.append(f"Row {i}: Bearish trend but SuperTrend ({supertrend:.2f}) <= close ({close:.2f}) - should be red line above price")
    
    if errors:
        print(f"❌ Found {len(errors)} charting color logic errors:")
        for error in errors[:5]:
            print(f"   {error}")
        return False
    else:
        print("✅ Charting color logic is correct")
        return True


def test_signal_consistency():
    """Test that signals are consistent across different parameter sets."""
    print("🧪 Testing Signal Consistency...")
    
    df = create_test_data_with_known_trends()
    
    # Test with different parameter sets
    param_sets = [
        {'atr_length': 5, 'min_mult': 1.0, 'max_mult': 2.0, 'step': 0.5},
        {'atr_length': 10, 'min_mult': 1.5, 'max_mult': 3.0, 'step': 0.5},
        {'atr_length': 15, 'min_mult': 2.0, 'max_mult': 4.0, 'step': 0.5},
    ]
    
    results = []
    
    for params in param_sets:
        st_ai = SuperTrendAI(
            df=df,
            atr_length=params['atr_length'],
            min_mult=params['min_mult'],
            max_mult=params['max_mult'],
            step=params['step'],
            perf_alpha=0.1,
            from_cluster='Best'
        )
        
        result_df, info = st_ai.calculate()
        
        # Count signals by type
        signals = result_df[result_df['signal'] != 0]
        buy_signals = len(signals[signals['signal'] == 1])
        sell_signals = len(signals[signals['signal'] == -1])
        
        results.append({
            'params': params,
            'buy_signals': buy_signals,
            'sell_signals': sell_signals,
            'total_signals': len(signals)
        })
    
    # Check that all parameter sets produce reasonable results
    errors = []
    for i, result in enumerate(results):
        if result['total_signals'] == 0:
            errors.append(f"Parameter set {i+1} produced no signals")
        elif result['buy_signals'] == 0 and result['sell_signals'] == 0:
            errors.append(f"Parameter set {i+1} produced no buy or sell signals")
    
    if errors:
        print(f"❌ Found {len(errors)} consistency errors:")
        for error in errors:
            print(f"   {error}")
        return False
    else:
        print(f"✅ Signal consistency validated across {len(param_sets)} parameter sets")
        for i, result in enumerate(results):
            print(f"   Set {i+1}: {result['buy_signals']} buy, {result['sell_signals']} sell signals")
        return True


def main():
    """Run all signal correctness tests."""
    print("🚀 Starting SuperTrend AI Signal Correctness Tests")
    print("=" * 60)
    
    tests = [
        test_trend_direction_logic,
        test_signal_timing,
        test_against_original_reference,
        test_charting_color_logic,
        test_signal_consistency,
    ]
    
    passed = 0
    total = len(tests)
    
    for test_func in tests:
        try:
            if test_func():
                passed += 1
            print()  # Add spacing between tests
        except Exception as e:
            print(f"❌ Test {test_func.__name__} failed with exception: {e}")
            import traceback
            traceback.print_exc()
            print()
    
    print("=" * 60)
    print(f"📊 Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("✅ All signal correctness tests passed! SuperTrend AI logic is correct.")
        return True
    else:
        print(f"❌ {total - passed} tests failed. SuperTrend AI logic needs fixing.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
