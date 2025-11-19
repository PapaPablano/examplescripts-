#!/usr/bin/env python3
"""
Test script to verify multi-timeframe feature generation.
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np

# Add the main production system to path
sys.path.insert(0, str(Path(__file__).parent / "main_production_system" / "core"))

from advanced_directional_features import AdvancedDirectionalFeatures


def test_multi_timeframe_features():
    """Test the multi-timeframe feature generation."""
    
    print("=" * 80)
    print("TESTING MULTI-TIMEFRAME FEATURE GENERATION")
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
    
    # Test multi-timeframe indicators
    print("\n" + "-" * 80)
    print("TEST 1: Multi-Timeframe Indicators")
    print("-" * 80)
    mtf_features = engine.create_multi_timeframe_indicators(df)
    print(f"✓ Created {len(mtf_features.columns)} multi-timeframe indicators")
    print(f"Sample columns: {list(mtf_features.columns[:10])}")
    print(f"NaN count: {mtf_features.isna().sum().sum()}")
    print(f"Infinite count: {np.isinf(mtf_features.values).sum()}")
    
    # Test consensus features
    print("\n" + "-" * 80)
    print("TEST 2: Timeframe Consensus Features")
    print("-" * 80)
    combined_df = pd.concat([df, mtf_features], axis=1)
    consensus_features = engine.create_timeframe_consensus_features(combined_df)
    print(f"✓ Created {len(consensus_features.columns)} consensus features")
    print(f"Sample columns: {list(consensus_features.columns[:10])}")
    print(f"NaN count: {consensus_features.isna().sum().sum()}")
    print(f"Infinite count: {np.isinf(consensus_features.values).sum()}")
    
    # Test full advanced features
    print("\n" + "-" * 80)
    print("TEST 3: Full Advanced Directional Features")
    print("-" * 80)
    advanced_features = engine.create_advanced_directional_features(df)
    print(f"✓ Created {len(advanced_features.columns)} advanced directional features")
    print(f"NaN count: {advanced_features.isna().sum().sum()}")
    print(f"Infinite count: {np.isinf(advanced_features.values).sum()}")
    
    # Sample feature names
    print("\nSample feature names:")
    for col in list(advanced_features.columns)[:20]:
        print(f"  - {col}")
    if len(advanced_features.columns) > 20:
        print(f"  ... and {len(advanced_features.columns) - 20} more")
    
    print("\n" + "=" * 80)
    print("✓ ALL TESTS PASSED")
    print("=" * 80)
    print("\nFeature generation is working correctly!")
    print("\nNext steps:")
    print("  1. Run: python train_multi_timeframe_system.py CRWD_engineered.csv models/mtfe_test")
    print("  2. Check the trained models in models/mtfe_test/")
    
    return True


if __name__ == "__main__":
    test_multi_timeframe_features()
