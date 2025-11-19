#!/usr/bin/env python3
"""
Debug _ensure_series Function

Debug the _ensure_series function to see why it's not working.
"""

import pandas as pd
import numpy as np
from main_production_system.core.advanced_directional_features import AdvancedDirectionalFeatures
from multi_timeframe_ensemble_advanced import AdvancedTimeframeSpecificModel


def debug_ensure_series():
    """Debug the _ensure_series function."""
    
    print("🔍 DEBUGGING _ensure_series FUNCTION")
    print("=" * 60)
    
    # Load and prepare data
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
    
    # Simulate walk-forward validation (Fold 1)
    train_size = 1500
    train_data = full_data.iloc[:train_size].copy()
    
    # Get feature columns
    feature_cols = [col for col in train_data.columns 
                   if col not in ['open', 'high', 'low', 'close', 'volume', 'timestamp', 'target']]
    
    X = train_data[feature_cols]
    y = train_data['target']
    
    print(f"Data shape: {X.shape}")
    print()
    
    # Create model
    model = AdvancedTimeframeSpecificModel(5, "debug_models")
    all_features = model.get_features_for_timeframe(X, 5)
    
    print(f"Selected features: {len(all_features)}")
    print()
    
    # Test _ensure_series function on the problematic column
    print("Testing _ensure_series function...")
    
    col = 'kdj_tf_bullish_count'
    print(f"Testing column: {col}")
    
    if col in X.columns:
        print(f"Column exists in X")
        print(f"X[col] type: {type(X[col])}")
        print(f"X[col] shape: {X[col].shape}")
        
        if isinstance(X[col], pd.DataFrame):
            print(f"X[col] is DataFrame with columns: {list(X[col].columns)}")
            print(f"X[col] dtypes: {X[col].dtypes}")
        
        # Test _ensure_series
        try:
            result = model._ensure_series(X, col)
            print(f"_ensure_series result type: {type(result)}")
            print(f"_ensure_series result shape: {result.shape}")
            print(f"_ensure_series result dtype: {result.dtype}")
            print("✅ _ensure_series worked!")
        except Exception as e:
            print(f"❌ _ensure_series failed: {e}")
            import traceback
            traceback.print_exc()
    else:
        print(f"Column {col} not found in X")
    
    print()
    
    # Test on a few more columns
    print("Testing _ensure_series on multiple columns...")
    
    test_cols = all_features[:5]  # Test first 5 features
    
    for col in test_cols:
        if col in X.columns:
            try:
                result = model._ensure_series(X, col)
                print(f"  {col}: ✅ {type(result)} - {result.shape}")
            except Exception as e:
                print(f"  {col}: ❌ {e}")
        else:
            print(f"  {col}: ❌ Not found")
    
    print()
    
    # Test the full cleaning process
    print("Testing full cleaning process...")
    
    valid_features = []
    for col in all_features:
        if col in X.columns:
            if isinstance(X[col], pd.Series):
                valid_features.append(col)
            else:
                print(f"  {col}: DataFrame, will be processed by _ensure_series")
    
    print(f"Valid features: {len(valid_features)}")
    
    # Create clean DataFrame
    X_clean = pd.DataFrame(index=X.index)
    
    for col in valid_features[:10]:  # Test first 10
        try:
            series_data = model._ensure_series(X, col)
            X_clean[col] = series_data
            print(f"  {col}: ✅ Added to X_clean")
        except Exception as e:
            print(f"  {col}: ❌ {e}")
    
    print(f"X_clean shape: {X_clean.shape}")
    print(f"X_clean columns: {list(X_clean.columns)}")
    
    # Test dtype checking on X_clean
    print("\nTesting dtype checking on X_clean...")
    
    for col in X_clean.columns:
        try:
            if X_clean[col].dtype == 'object':
                print(f"  {col}: Converting to numeric")
                X_clean[col] = pd.to_numeric(X_clean[col], errors='coerce')
            else:
                print(f"  {col}: Already numeric ({X_clean[col].dtype})")
        except Exception as e:
            print(f"  {col}: ❌ Error: {e}")


if __name__ == "__main__":
    print("🔧 _ensure_series DEBUG")
    print("=" * 60)
    print()
    
    debug_ensure_series()
    
    print("\n" + "=" * 60)
    print("🎯 _ensure_series DEBUG COMPLETE")
    print("=" * 60)
