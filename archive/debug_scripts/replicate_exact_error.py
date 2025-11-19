#!/usr/bin/env python3
"""
Replicate Exact Error

This script replicates the exact error from the walk-forward validation.
"""

import pandas as pd
import numpy as np
from main_production_system.core.advanced_directional_features import AdvancedDirectionalFeatures
from multi_timeframe_ensemble_advanced import AdvancedTimeframeSpecificModel


def replicate_exact_error():
    """Replicate the exact error from walk-forward validation."""
    
    print("🔍 REPLICATING EXACT ERROR")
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
    
    # Simulate walk-forward validation (Fold 1)
    train_size = 1500
    train_data = full_data.iloc[:train_size].copy()
    
    # Get feature columns
    feature_cols = [col for col in train_data.columns 
                   if col not in ['open', 'high', 'low', 'close', 'volume', 'timestamp', 'target']]
    
    X = train_data[feature_cols]
    y = train_data['target']
    
    print(f"Data shape: {X.shape}")
    print(f"Target shape: {y.shape}")
    
    # Create model and get features for timeframe 5
    model = AdvancedTimeframeSpecificModel(5, "debug_models")
    all_features = model.get_features_for_timeframe(X, 5)
    
    print(f"Selected features: {len(all_features)}")
    
    # Now replicate the exact error from the training method
    print("\nReplicating exact training method...")
    
    # This is the exact code from the training method
    valid_features = []
    for col in all_features:
        if col in X.columns:
            if isinstance(X[col], pd.Series):
                valid_features.append(col)
            else:
                print(f"   ⚠️  Skipping multi-column feature: {col} (type: {type(X[col])})")
        else:
            print(f"   ⚠️  Feature not found: {col}")
    
    print(f"Valid features: {len(valid_features)}")
    
    if not valid_features:
        print("❌ No valid features found")
        return
    
    X_filtered = X[valid_features].dropna()
    y_filtered = y.loc[X_filtered.index]
    
    print(f"Filtered data shape: {X_filtered.shape}")
    print(f"Target shape: {y_filtered.shape}")
    
    # Now replicate the exact dtype checking that's failing
    print("\nReplicating dtype checking...")
    
    for col in X_filtered.columns:
        print(f"   Processing {col}...")
        print(f"      Type: {type(X_filtered[col])}")
        print(f"      Shape: {X_filtered[col].shape}")
        
        try:
            if X_filtered[col].dtype == 'object':
                print(f"      Converting {col} to numeric")
                X_filtered[col] = pd.to_numeric(X_filtered[col], errors='coerce')
        except Exception as e:
            print(f"      ❌ ERROR: {e}")
            print(f"      This is the exact error from walk-forward validation!")
            
            # Let's investigate this specific column
            print(f"\n   🔍 INVESTIGATING {col}:")
            print(f"      X_filtered[col] type: {type(X_filtered[col])}")
            print(f"      X_filtered[col] shape: {X_filtered[col].shape}")
            
            if isinstance(X_filtered[col], pd.DataFrame):
                print(f"      DataFrame columns: {list(X_filtered[col].columns)}")
                print(f"      DataFrame dtypes: {X_filtered[col].dtypes}")
                
                # Try to convert to Series
                print(f"      Trying to convert to Series...")
                try:
                    series_version = X_filtered[col].iloc[:, 0]  # Take first column
                    print(f"      First column type: {type(series_version)}")
                    print(f"      First column dtype: {series_version.dtype}")
                except Exception as e2:
                    print(f"      Error converting to Series: {e2}")
            
            break
    
    print("\nThis should show the exact error!")


if __name__ == "__main__":
    print("🔧 EXACT ERROR REPLICATION")
    print("=" * 60)
    print()
    
    replicate_exact_error()
    
    print("\n" + "=" * 60)
    print("🎯 ERROR REPLICATION COMPLETE")
    print("=" * 60)
