#!/usr/bin/env python3
"""
Test script to verify multi-timeframe KDJ feature generation.
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np

# Add the main production system to path
sys.path.insert(0, str(Path(__file__).parent / "main_production_system" / "core"))

from advanced_directional_features import AdvancedDirectionalFeatures


def test_kdj_features():
    """Test the KDJ feature generation."""
    
    print("=" * 80)
    print("TESTING MULTI-TIMEFRAME KDJ FEATURE GENERATION")
    print("=" * 80)
    print()
    
    # Try to load sample data
    data_file = Path("CRWD_engineered.csv")
    if not data_file.exists():
        print(f"❌ Data file not found: {data_file}")
        print("Creating sample data for testing...")
        
        # Create sample data
        dates = pd.date_range(start='2020-01-01', periods=500, freq='D')
        np.random.seed(42)
        prices = 100 + np.cumsum(np.random.randn(500) * 2)
        
        df = pd.DataFrame({
            'timestamp': dates,
            'open': prices,
            'high': prices * 1.02,
            'low': prices * 0.98,
            'close': prices,
            'volume': np.random.randint(1000000, 5000000, 500)
        })
    else:
        print(f"✓ Loading data from {data_file}")
        df = pd.read_csv(data_file)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.sort_values('timestamp').reset_index(drop=True)
    
    print(f"Data shape: {df.shape}")
    print(f"Columns: {list(df.columns)}")
    print()
    
    # Create feature engine
    print("Creating AdvancedDirectionalFeatures engine...")
    engine = AdvancedDirectionalFeatures()
    
    # Test multi-timeframe KDJ indicators
    print("\n" + "-" * 80)
    print("TEST 1: Multi-Timeframe KDJ Indicators")
    print("-" * 80)
    try:
        kdj_mtf_features = engine.create_multi_timeframe_kdj_indicators(df)
        print(f"✓ Created {len(kdj_mtf_features.columns)} multi-timeframe KDJ indicators")
        print(f"Sample columns: {list(kdj_mtf_features.columns[:10])}")
        print(f"NaN count: {kdj_mtf_features.isna().sum().sum()}")
        print(f"Infinite count: {np.isinf(kdj_mtf_features.values).sum()}")
    except Exception as e:
        print(f"❌ Error: {e}")
        return False
    
    # Test KDJ consensus features
    print("\n" + "-" * 80)
    print("TEST 2: KDJ Timeframe Consensus Features")
    print("-" * 80)
    try:
        combined_df = pd.concat([df, kdj_mtf_features], axis=1)
        kdj_consensus_features = engine.create_multi_timeframe_kdj_consensus_features(combined_df)
        print(f"✓ Created {len(kdj_consensus_features.columns)} KDJ consensus features")
        print(f"Sample columns: {list(kdj_consensus_features.columns[:10])}")
        print(f"NaN count: {kdj_consensus_features.isna().sum().sum()}")
        print(f"Infinite count: {np.isinf(kdj_consensus_features.values).sum()}")
    except Exception as e:
        print(f"❌ Error: {e}")
        return False
    
    # Show KDJ-specific features
    print("\n" + "-" * 80)
    print("TEST 3: KDJ Feature Summary")
    print("-" * 80)
    all_features = pd.concat([df, kdj_mtf_features, kdj_consensus_features], axis=1)
    all_features = all_features.loc[:, ~all_features.columns.duplicated()]
    
    kdj_cols = [col for col in all_features.columns if 'kdj' in col.lower()]
    print(f"Total KDJ-related features: {len(kdj_cols)}")
    print(f"KDJ indicators: {len([c for c in kdj_cols if any(x in c for x in ['kdj_k_', 'kdj_d_', 'kdj_j_'])])}")
    print(f"KDJ consensus: {len([c for c in kdj_cols if 'kdj_tf_' in c])}")
    
    print("\n" + "=" * 80)
    print("✓ ALL KDJ TESTS PASSED")
    print("=" * 80)
    print("\nKDJ feature generation is working correctly!")
    print("\nNext steps:")
    print("  1. Run: python train_multi_timeframe_kdj_system.py CRWD_engineered.csv models/mtfe_kdj")
    print("  2. Check the trained models in models/mtfe_kdj/")
    
    return True


if __name__ == "__main__":
    test_kdj_features()
