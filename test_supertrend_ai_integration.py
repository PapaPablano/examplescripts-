"""
SuperTrend AI Integration Validation Script
Tests K-Means clustering, adaptive factor, and feature generation
"""

import sys
sys.path.insert(0, '.')

import pandas as pd
import numpy as np
import logging
from main_production_system.core.supertrend_ai import SuperTrendAI

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_supertrend_ai():
    """Test SuperTrend AI with sample data"""
    print("="*80)
    print("PHASE 4: SuperTrend AI Integration Test")
    print("="*80)
    
    # Create sample OHLCV data
    np.random.seed(42)
    dates = pd.date_range('2024-01-01', periods=200, freq='D')
    
    # Simulate trending data
    base_price = 100
    trend = np.cumsum(np.random.randn(200) * 0.5) + base_price
    
    df = pd.DataFrame({
        'open': trend + np.random.randn(200) * 0.2,
        'high': trend + np.abs(np.random.randn(200) * 0.5),
        'low': trend - np.abs(np.random.randn(200) * 0.5),
        'close': trend + np.random.randn(200) * 0.2
    }, index=dates)
    
    print(f"\n1. Sample Data Generated:")
    print(f"   - Rows: {len(df)}")
    print(f"   - Columns: {list(df.columns)}")
    print(f"   - Price range: ${df['close'].min():.2f} - ${df['close'].max():.2f}")
    
    # Initialize SuperTrend AI
    print(f"\n2. Initializing SuperTrend AI:")
    print(f"   - ATR Length: 10")
    print(f"   - Factor Range: 1.0 - 5.0 (step 0.5)")
    print(f"   - Perf Alpha: 10")
    print(f"   - Cluster: Best")
    
    st_ai = SuperTrendAI(
        df=df,
        atr_length=10,
        min_mult=1,
        max_mult=5,
        step=0.5,
        perf_alpha=10,
        from_cluster='Best'
    )
    
    # Calculate
    print(f"\n3. Calculating SuperTrend AI...")
    result_df, info = st_ai.calculate()
    
    # Display results
    print(f"\n4. Results:")
    print(f"   ✅ Adaptive Factor: {info['target_factor']:.2f}x ATR")
    print(f"   ✅ Performance Index: {info['performance_index']:.3f}")
    print(f"   ✅ Cluster Mapping: {info['cluster_mapping']}")
    
    # Count signals
    buy_signals = (result_df['signal'] == 1).sum()
    sell_signals = (result_df['signal'] == -1).sum()
    print(f"   ✅ Buy Signals: {buy_signals}")
    print(f"   ✅ Sell Signals: {sell_signals}")
    
    # Check columns
    expected_cols = ['supertrend', 'trend', 'perf_ama', 'target_factor', 'atr', 'signal']
    missing_cols = [col for col in expected_cols if col not in result_df.columns]
    
    if missing_cols:
        print(f"   ❌ Missing columns: {missing_cols}")
        return False
    else:
        print(f"   ✅ All expected columns present: {expected_cols}")
    
    # Validate trends
    uptrend_pct = (result_df['trend'] == 1).sum() / len(result_df) * 100
    downtrend_pct = (result_df['trend'] == 0).sum() / len(result_df) * 100
    print(f"\n5. Trend Distribution:")
    print(f"   - Uptrend: {uptrend_pct:.1f}%")
    print(f"   - Downtrend: {downtrend_pct:.1f}%")
    
    # Score calculation (0-10)
    score = int(info['performance_index'] * 10)
    print(f"\n6. Signal Strength Score: {score}/10")
    if score >= 7:
        print(f"   ✅ Strong signal (score >= 7)")
    elif score >= 4:
        print(f"   ⚠️  Moderate signal (4-6)")
    else:
        print(f"   ❌ Weak signal (score < 4)")
    
    print("\n" + "="*80)
    print("✅ SuperTrend AI Integration Test PASSED")
    print("="*80)
    return True


def test_feature_integration():
    """Test feature_engine.py integration"""
    print("\n" + "="*80)
    print("Feature Engine Integration Test")
    print("="*80)
    
    try:
        from main_production_system.dashboard.core.feature_engine import engineer_supertrend_features
        
        # Create sample data
        np.random.seed(42)
        dates = pd.date_range('2024-01-01', periods=100, freq='D')
        df = pd.DataFrame({
            'open': 100 + np.random.randn(100),
            'high': 102 + np.random.randn(100),
            'low': 98 + np.random.randn(100),
            'close': 100 + np.cumsum(np.random.randn(100) * 0.5)
        }, index=dates)
        
        print("\n1. Calling engineer_supertrend_features()...")
        features = engineer_supertrend_features(df, atr_length=10)
        
        print(f"\n2. Features Generated:")
        print(f"   - Rows: {len(features)}")
        print(f"   - Columns: {list(features.columns)}")
        
        # Check for AI features
        ai_features = ['target_factor', 'performance_index', 'perf_ama', 'supertrend_trend', 'atr_adaptive']
        present = [f for f in ai_features if f in features.columns]
        missing = [f for f in ai_features if f not in features.columns]
        
        print(f"\n3. AI Features Check:")
        for feat in present:
            value = features[feat].iloc[-1]
            print(f"   ✅ {feat}: {value:.4f}")
        
        if missing:
            print(f"   ❌ Missing: {missing}")
            return False
        
        print("\n" + "="*80)
        print("✅ Feature Engine Integration PASSED")
        print("="*80)
        return True
        
    except Exception as e:
        print(f"\n❌ Feature Engine Test FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("\n🚀 Starting SuperTrend AI Validation Suite\n")
    
    # Run tests
    test1_pass = test_supertrend_ai()
    test2_pass = test_feature_integration()
    
    # Summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    print(f"SuperTrend AI Core:       {'✅ PASS' if test1_pass else '❌ FAIL'}")
    print(f"Feature Engine Integration: {'✅ PASS' if test2_pass else '❌ FAIL'}")
    
    if test1_pass and test2_pass:
        print("\n🎉 ALL TESTS PASSED - SuperTrend AI Ready for Production!")
        print("\nNext Steps:")
        print("1. Open dashboard: http://localhost:8501")
        print("2. Select CRWD, 1d timeframe")
        print("3. Verify SuperTrend AI plot shows:")
        print("   - Adaptive factor (e.g., 2.8x ATR)")
        print("   - Green/red line segments with gaps at reversals")
        print("   - Cyan dashed Perf AMA line")
        print("   - Score labels (0-10) at buy/sell signals")
        print("   - Volume + RSI subplots")
        sys.exit(0)
    else:
        print("\n❌ TESTS FAILED - Check errors above")
        sys.exit(1)
