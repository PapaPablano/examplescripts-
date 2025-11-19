#!/usr/bin/env python3
"""
Debug Advanced Ensemble DataFrame Issue

Tests the exact scenario that's failing in the Advanced ensemble training.
"""

import pandas as pd
import numpy as np
from main_production_system.core.advanced_directional_features import AdvancedDirectionalFeatures
from multi_timeframe_ensemble_advanced import AdvancedTimeframeSpecificModel


def debug_advanced_ensemble():
    """Debug the exact scenario causing the DataFrame error."""
    
    print("🔍 DEBUGGING ADVANCED ENSEMBLE DATAFRAME ISSUE")
    print("=" * 60)
    
    # Load and prepare data exactly like in walk-forward validation
    print("1. Loading data...")
    data = pd.read_csv("data_NASDAQ_CRWD_2y_1h.csv")
    
    if 'timestamp' in data.columns:
        data['timestamp'] = pd.to_datetime(data['timestamp'])
        data = data.set_index('timestamp')
    
    print(f"   Data shape: {data.shape}")
    
    # Generate features exactly like in walk-forward validation
    print("2. Generating features...")
    feature_engine = AdvancedDirectionalFeatures()
    
    # KDJ features
    kdj_features = feature_engine.create_multi_timeframe_kdj_indicators(data)
    data_with_kdj = pd.concat([data, kdj_features], axis=1)
    print(f"   KDJ features: {len(kdj_features.columns)}")
    
    # Consensus features
    consensus_features = feature_engine.create_multi_timeframe_kdj_consensus_features(data_with_kdj)
    data_with_consensus = pd.concat([data_with_kdj, consensus_features], axis=1)
    print(f"   Consensus features: {len(consensus_features.columns)}")
    
    # Advanced features
    advanced_features = feature_engine.create_advanced_directional_features(data_with_consensus)
    full_data = pd.concat([data_with_consensus, advanced_features], axis=1)
    print(f"   Advanced features: {len(advanced_features.columns)}")
    print(f"   Total features: {len(full_data.columns)}")
    
    # Prepare target
    full_data['target'] = full_data['close'].pct_change().shift(-1)
    full_data = full_data.dropna(subset=['target'])
    
    print(f"   Data with target: {full_data.shape}")
    
    # Simulate the exact training scenario
    print("3. Simulating Advanced ensemble training...")
    
    # Get feature columns (exclude non-feature columns)
    feature_cols = [col for col in full_data.columns 
                   if col not in ['open', 'high', 'low', 'close', 'volume', 'timestamp', 'target']]
    
    X = full_data[feature_cols]
    y = full_data['target']
    
    print(f"   Feature matrix shape: {X.shape}")
    print(f"   Target shape: {y.shape}")
    
    # Test the exact feature selection logic
    print("4. Testing feature selection for timeframe 5...")
    
    model = AdvancedTimeframeSpecificModel(5, "debug_models")
    
    # Get features for timeframe 5
    all_features = model.get_features_for_timeframe(X, 5)
    print(f"   Selected features: {len(all_features)}")
    
    # Check each selected feature
    print("5. Checking each selected feature...")
    
    dataframe_features = []
    series_features = []
    missing_features = []
    
    for col in all_features:
        if col in X.columns:
            feature_data = X[col]
            if isinstance(feature_data, pd.DataFrame):
                dataframe_features.append((col, feature_data.shape))
            elif isinstance(feature_data, pd.Series):
                series_features.append(col)
            else:
                print(f"   ⚠️  {col}: {type(feature_data)}")
        else:
            missing_features.append(col)
    
    print(f"   ✅ Series features: {len(series_features)}")
    print(f"   ❌ DataFrame features: {len(dataframe_features)}")
    print(f"   ❌ Missing features: {len(missing_features)}")
    
    if dataframe_features:
        print("\n🚨 DATAFRAME FEATURES FOUND:")
        for col, shape in dataframe_features:
            print(f"   {col}: {shape}")
            print(f"      Columns: {list(X[col].columns) if hasattr(X[col], 'columns') else 'N/A'}")
    
    if missing_features:
        print("\n❌ MISSING FEATURES:")
        for col in missing_features[:10]:  # Show first 10
            print(f"   {col}")
        if len(missing_features) > 10:
            print(f"   ... and {len(missing_features) - 10} more")
    
    # Test the exact training code path
    print("6. Testing exact training code path...")
    
    try:
        # This is the exact code from the Advanced ensemble
        valid_features = []
        for col in all_features:
            if col in X.columns:
                if isinstance(X[col], pd.Series):
                    valid_features.append(col)
                else:
                    print(f"   ⚠️  Skipping multi-column feature: {col} (type: {type(X[col])})")
            else:
                print(f"   ⚠️  Feature not found: {col}")
        
        print(f"   Valid features: {len(valid_features)}")
        
        if valid_features:
            X_filtered = X[valid_features].dropna()
            y_filtered = y.loc[X_filtered.index]
            
            print(f"   Filtered data shape: {X_filtered.shape}")
            print(f"   Target shape: {y_filtered.shape}")
            
            # Test the exact dtype checking code
            print("7. Testing dtype checking...")
            
            for col in X_filtered.columns:
                try:
                    if X_filtered[col].dtype == 'object':
                        print(f"   Converting {col} to numeric")
                        X_filtered[col] = pd.to_numeric(X_filtered[col], errors='coerce')
                except Exception as e:
                    print(f"   ❌ Error processing {col}: {e}")
                    print(f"      Type: {type(X_filtered[col])}")
                    print(f"      Shape: {X_filtered[col].shape if hasattr(X_filtered[col], 'shape') else 'No shape'}")
                    break
            
            print("   ✅ Dtype checking completed")
            
        else:
            print("   ❌ No valid features found")
            
    except Exception as e:
        print(f"   ❌ Error in training code path: {e}")
        import traceback
        traceback.print_exc()
    
    return dataframe_features, series_features, missing_features


if __name__ == "__main__":
    print("🔧 ADVANCED ENSEMBLE DEBUG")
    print("=" * 60)
    print()
    
    dataframe_features, series_features, missing_features = debug_advanced_ensemble()
    
    print("\n" + "=" * 60)
    print("🎯 DEBUG COMPLETE")
    print("=" * 60)
    
    if dataframe_features:
        print("❌ ISSUE CONFIRMED: DataFrame features in training pipeline")
    elif missing_features:
        print("❌ ISSUE: Missing features in training pipeline")
    else:
        print("✅ NO ISSUE: All features are Series and available")
    
    print("\nThis should help identify the exact cause of the error!")
