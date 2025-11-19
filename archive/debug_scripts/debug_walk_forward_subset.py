#!/usr/bin/env python3
"""
Debug Walk-Forward Subset Issue

The issue might be happening when we subset the data for walk-forward validation.
"""

import pandas as pd
import numpy as np
from main_production_system.core.advanced_directional_features import AdvancedDirectionalFeatures


def debug_walk_forward_subset():
    """Debug the walk-forward subset issue."""
    
    print("🔍 DEBUGGING WALK-FORWARD SUBSET ISSUE")
    print("=" * 60)
    
    # Load and prepare data exactly like in walk-forward validation
    data = pd.read_csv("data_NASDAQ_CRWD_2y_1h.csv")
    if 'timestamp' in data.columns:
        data['timestamp'] = pd.to_datetime(data['timestamp'])
        data = data.set_index('timestamp')
    
    # Generate features
    feature_engine = AdvancedDirectionalFeatures()
    kdj_features = feature_engine.create_multi_timeframe_kdj_indicators(data)
    data_with_kdj = pd.concat([data, kdj_features], axis=1)
    consensus_features = feature_engine.create_multi_timeframe_kdj_consensus_features(data_with_kdj)
    data_with_consensus = pd.concat([data_with_kdj, consensus_features], axis=1)
    advanced_features = feature_engine.create_advanced_directional_features(data_with_consensus)
    full_data = pd.concat([data_with_consensus, advanced_features], axis=1)
    
    # Add target
    full_data['target'] = full_data['close'].pct_change().shift(-1)
    full_data = full_data.dropna(subset=['target'])
    
    print(f"Full data shape: {full_data.shape}")
    
    # Simulate walk-forward validation subset (Fold 1)
    train_size = 1500
    train_data = full_data.iloc[:train_size].copy()
    
    print(f"Train data shape: {train_data.shape}")
    
    # Get feature columns
    feature_cols = [col for col in train_data.columns 
                   if col not in ['open', 'high', 'low', 'close', 'volume', 'timestamp', 'target']]
    
    X = train_data[feature_cols]
    y = train_data['target']
    
    print(f"Feature matrix shape: {X.shape}")
    print(f"Target shape: {y.shape}")
    
    # Check kdj_tf_bullish_count in the subset
    print("\n1. Checking kdj_tf_bullish_count in subset...")
    
    if 'kdj_tf_bullish_count' in X.columns:
        feature_data = X['kdj_tf_bullish_count']
        print(f"   Type: {type(feature_data)}")
        print(f"   Shape: {feature_data.shape}")
        
        if isinstance(feature_data, pd.DataFrame):
            print("   ❌ It's a DataFrame in subset!")
            print(f"   Columns: {list(feature_data.columns)}")
        else:
            print("   ✅ It's a Series in subset")
    else:
        print("   ❌ kdj_tf_bullish_count not found in subset")
    
    # Check all columns for DataFrames in subset
    print("\n2. Checking all columns for DataFrames in subset...")
    
    dataframe_cols = []
    for col in X.columns:
        if isinstance(X[col], pd.DataFrame):
            dataframe_cols.append((col, X[col].shape))
    
    if dataframe_cols:
        print(f"   ❌ Found {len(dataframe_cols)} DataFrame columns in subset:")
        for col, shape in dataframe_cols:
            print(f"      {col}: {shape}")
    else:
        print("   ✅ No DataFrame columns in subset")
    
    # Compare with full dataset
    print("\n3. Comparing with full dataset...")
    
    full_feature_cols = [col for col in full_data.columns 
                        if col not in ['open', 'high', 'low', 'close', 'volume', 'timestamp', 'target']]
    X_full = full_data[full_feature_cols]
    
    if 'kdj_tf_bullish_count' in X_full.columns:
        full_feature_data = X_full['kdj_tf_bullish_count']
        print(f"   Full dataset - Type: {type(full_feature_data)}")
        print(f"   Full dataset - Shape: {full_feature_data.shape}")
        
        if isinstance(full_feature_data, pd.DataFrame):
            print("   ❌ Full dataset also has DataFrame!")
        else:
            print("   ✅ Full dataset has Series")
    
    # Check if the issue is in the concat operations
    print("\n4. Checking concat operations...")
    
    # Test each concat step
    print("   Testing KDJ concat...")
    test_data = data.copy()
    kdj_test = feature_engine.create_multi_timeframe_kdj_indicators(test_data)
    test_with_kdj = pd.concat([test_data, kdj_test], axis=1)
    
    if 'kdj_tf_bullish_count' in test_with_kdj.columns:
        kdj_feature = test_with_kdj['kdj_tf_bullish_count']
        print(f"      After KDJ concat: {type(kdj_feature)} - {kdj_feature.shape}")
    
    print("   Testing consensus concat...")
    consensus_test = feature_engine.create_multi_timeframe_kdj_consensus_features(test_with_kdj)
    test_with_consensus = pd.concat([test_with_kdj, consensus_test], axis=1)
    
    if 'kdj_tf_bullish_count' in test_with_consensus.columns:
        consensus_feature = test_with_consensus['kdj_tf_bullish_count']
        print(f"      After consensus concat: {type(consensus_feature)} - {consensus_feature.shape}")
    
    print("   Testing advanced concat...")
    advanced_test = feature_engine.create_advanced_directional_features(test_with_consensus)
    test_with_advanced = pd.concat([test_with_consensus, advanced_test], axis=1)
    
    if 'kdj_tf_bullish_count' in test_with_advanced.columns:
        advanced_feature = test_with_advanced['kdj_tf_bullish_count']
        print(f"      After advanced concat: {type(advanced_feature)} - {advanced_feature.shape}")
    
    return dataframe_cols


if __name__ == "__main__":
    print("🔧 WALK-FORWARD SUBSET DEBUG")
    print("=" * 60)
    print()
    
    dataframe_cols = debug_walk_forward_subset()
    
    print("\n" + "=" * 60)
    print("🎯 SUBSET DEBUG COMPLETE")
    print("=" * 60)
    
    if dataframe_cols:
        print("❌ ISSUE FOUND: DataFrame columns in walk-forward subset")
    else:
        print("✅ NO ISSUE: All columns are Series in subset")
    
    print("\nThis should reveal if the issue is in the subsetting process!")
