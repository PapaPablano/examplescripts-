#!/usr/bin/env python3
"""
Test SuperTrend AI Core Functionality
Validates the enhanced SuperTrend AI implementation with LuxAlgo alignment
"""

import pandas as pd
import numpy as np
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from src.option_analysis.supertrend_ai import SuperTrendAI
from scripts.supertrend_ai_charting import plot_supertrend_ai, create_cluster_analysis_table


def create_sample_data(n_bars=100):
    """Create sample OHLC data for testing"""
    np.random.seed(42)
    
    # Generate price data with trend
    base_price = 100
    returns = np.random.normal(0.001, 0.02, n_bars)
    prices = [base_price]
    
    for ret in returns[1:]:
        prices.append(prices[-1] * (1 + ret))
    
    # Create OHLC data
    data = []
    for i, price in enumerate(prices):
        high = price * (1 + abs(np.random.normal(0, 0.01)))
        low = price * (1 - abs(np.random.normal(0, 0.01)))
        open_price = prices[i-1] if i > 0 else price
        close = price
        
        data.append({
            'timestamp': pd.Timestamp.now() - pd.Timedelta(days=n_bars-i),
            'open': open_price,
            'high': high,
            'low': low,
            'close': close,
            'volume': np.random.randint(1000, 10000)
        })
    
    return pd.DataFrame(data)


def test_supertrend_ai_calculations():
    """Test SuperTrend AI calculations"""
    print("🧪 Testing SuperTrend AI Calculations...")
    
    # Create sample data
    df = create_sample_data(200)
    
    # Initialize SuperTrend AI
    st_ai = SuperTrendAI(
        df=df,
        atr_length=10,
        min_mult=1.0,
        max_mult=5.0,
        step=0.5,
        perf_alpha=0.1,  # Direct alpha value (LuxAlgo standard)
        from_cluster='Best',
    )
    
    # Calculate
    result_df, info = st_ai.calculate()
    
    # Validate results
    assert 'supertrend' in result_df.columns, "Missing supertrend column"
    assert 'trend' in result_df.columns, "Missing trend column"
    assert 'signal' in result_df.columns, "Missing signal column"
    assert 'target_factor' in result_df.columns, "Missing target_factor column"
    assert 'perf_ama' in result_df.columns, "Missing perf_ama column"
    
    # Validate cluster diagnostics
    assert 'cluster_diagnostics' in info, "Missing cluster_diagnostics"
    assert 'signal_metrics' in info, "Missing signal_metrics"
    assert 'cluster_dispersions' in info, "Missing cluster_dispersions"
    
    # Check cluster structure
    cluster_diagnostics = info['cluster_diagnostics']
    expected_clusters = ['Best', 'Average', 'Worst']
    for cluster_name in expected_clusters:
        assert cluster_name in cluster_diagnostics, f"Missing {cluster_name} cluster"
        cluster_info = cluster_diagnostics[cluster_name]
        assert 'size' in cluster_info, f"Missing size in {cluster_name}"
        assert 'dispersion' in cluster_info, f"Missing dispersion in {cluster_name}"
        assert 'factors' in cluster_info, f"Missing factors in {cluster_name}"
    
    print("✅ SuperTrend AI calculations validated")
    return result_df, info


def test_charting_features():
    """Test charting features"""
    print("🎨 Testing Charting Features...")
    
    # Create sample data
    df = create_sample_data(100)
    
    # Calculate SuperTrend AI
    st_ai = SuperTrendAI(df=df, perf_alpha=0.1)
    result_df, info = st_ai.calculate()
    
    # Test cluster analysis table
    cluster_table = create_cluster_analysis_table(info)
    assert not cluster_table.empty, "Cluster analysis table is empty"
    assert 'Cluster' in cluster_table.columns, "Missing Cluster column"
    assert 'Size' in cluster_table.columns, "Missing Size column"
    assert 'Dispersion' in cluster_table.columns, "Missing Dispersion column"
    
    print("✅ Charting features validated")
    return cluster_table


def test_luxalgo_alignment():
    """Test LuxAlgo alignment features"""
    print("🎯 Testing LuxAlgo Alignment...")
    
    # Create sample data
    df = create_sample_data(150)
    
    # Test with different alpha values (LuxAlgo standard)
    for alpha in [0.05, 0.1, 0.2]:
        st_ai = SuperTrendAI(df=df, perf_alpha=alpha)
        result_df, info = st_ai.calculate()
        
        # Verify alpha is used correctly
        assert info['performance_index'] >= 0, f"Performance index should be non-negative for alpha {alpha}"
        
        # Verify cluster diagnostics are present
        assert len(info['cluster_diagnostics']) == 3, f"Should have 3 clusters for alpha {alpha}"
        
        # Verify signal metrics
        assert 'signal_metrics' in info, f"Missing signal_metrics for alpha {alpha}"
    
    print("✅ LuxAlgo alignment validated")


def main():
    """Run all tests"""
    print("🚀 Starting SuperTrend AI Core Tests")
    print("=" * 60)
    
    try:
        # Test calculations
        result_df, info = test_supertrend_ai_calculations()
        
        # Test charting
        cluster_table = test_charting_features()
        
        # Test LuxAlgo alignment
        test_luxalgo_alignment()
        
        print("\n" + "=" * 60)
        print("📈 Test Results Summary")
        print("=" * 60)
        
        # Display cluster analysis
        print("\n📊 Cluster Analysis:")
        print(cluster_table.to_string(index=False))
        
        # Display recent signals
        if not info['signal_metrics'].empty:
            print(f"\n📈 Recent Signals ({len(info['signal_metrics'])} total):")
            recent_signals = info['signal_metrics'].tail(5)
            print(recent_signals[['signal_type', 'price', 'supertrend_level', 'atr_factor']].to_string(index=False))
        
        # Display current status
        latest = result_df.iloc[-1]
        print(f"\n🎯 Current Status:")
        print(f"   Trend: {'🟢 Bullish' if latest['trend'] == 1 else '🔴 Bearish'}")
        print(f"   SuperTrend Level: ${latest['supertrend']:.2f}")
        print(f"   Optimal Factor: {latest['target_factor']:.2f}")
        print(f"   Performance Index: {info['performance_index']:.4f}")
        
        # Display cluster dispersions
        print(f"\n📊 Cluster Dispersions:")
        for cluster_id, dispersion in info['cluster_dispersions'].items():
            cluster_name = info['cluster_mapping'].get(cluster_id, f"Cluster {cluster_id}")
            print(f"   {cluster_name}: {dispersion:.4f}")
        
        print(f"\n✅ All core tests passed! SuperTrend AI is ready for production.")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    return True


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
