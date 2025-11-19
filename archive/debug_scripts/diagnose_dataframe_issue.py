#!/usr/bin/env python3
"""
Diagnostic Script: DataFrame vs Series Issue

Tests if the Advanced ensemble feature generation is creating DataFrames
instead of Series, which causes XGBoost to fail.
"""

import pandas as pd
import numpy as np
from main_production_system.core.advanced_directional_features import AdvancedDirectionalFeatures


def diagnose_feature_types():
    """Diagnose which features are DataFrames vs Series."""
    
    print("🔍 DIAGNOSING DATAFRAME vs SERIES ISSUE")
    print("=" * 60)
    
    # Load sample data
    print("Loading sample data...")
    data = pd.read_csv("data_NASDAQ_CRWD_2y_1h.csv")
    
    if 'timestamp' in data.columns:
        data['timestamp'] = pd.to_datetime(data['timestamp'])
        data = data.set_index('timestamp')
    
    print(f"Data shape: {data.shape}")
    print()
    
    # Generate features
    print("Generating features...")
    feature_engine = AdvancedDirectionalFeatures()
    
    # 1. KDJ features
    print("1. Generating KDJ features...")
    kdj_features = feature_engine.create_multi_timeframe_kdj_indicators(data)
    print(f"   KDJ features: {len(kdj_features.columns)}")
    
    # 2. Consensus features
    print("2. Generating consensus features...")
    data_with_kdj = pd.concat([data, kdj_features], axis=1)
    consensus_features = feature_engine.create_multi_timeframe_kdj_consensus_features(data_with_kdj)
    print(f"   Consensus features: {len(consensus_features.columns)}")
    
    # 3. Advanced features
    print("3. Generating advanced features...")
    data_with_consensus = pd.concat([data_with_kdj, consensus_features], axis=1)
    advanced_features = feature_engine.create_advanced_directional_features(data_with_consensus)
    print(f"   Advanced features: {len(advanced_features.columns)}")
    
    # Combine all features
    all_features = pd.concat([kdj_features, consensus_features, advanced_features], axis=1)
    print(f"\nTotal features: {len(all_features.columns)}")
    print()
    
    # Diagnose feature types
    print("🔍 DIAGNOSING FEATURE TYPES:")
    print("-" * 60)
    
    dataframe_features = []
    series_features = []
    other_types = []
    
    for col in all_features.columns:
        feature_data = all_features[col]
        
        if isinstance(feature_data, pd.DataFrame):
            dataframe_features.append((col, feature_data.shape))
        elif isinstance(feature_data, pd.Series):
            series_features.append(col)
        else:
            other_types.append((col, type(feature_data)))
    
    print(f"✅ Series features: {len(series_features)}")
    print(f"❌ DataFrame features: {len(dataframe_features)}")
    print(f"⚠️  Other types: {len(other_types)}")
    print()
    
    if dataframe_features:
        print("🚨 PROBLEMATIC DATAFRAME FEATURES:")
        print("-" * 40)
        for col, shape in dataframe_features[:10]:  # Show first 10
            print(f"  {col}: {shape}")
        if len(dataframe_features) > 10:
            print(f"  ... and {len(dataframe_features) - 10} more")
        print()
    
    if other_types:
        print("⚠️  OTHER TYPES:")
        print("-" * 20)
        for col, dtype in other_types:
            print(f"  {col}: {dtype}")
        print()
    
    # Test specific problematic features
    print("🧪 TESTING SPECIFIC FEATURES:")
    print("-" * 40)
    
    test_features = [
        'kdj_tf_bullish_count',
        'kdj_tf_bearish_count', 
        'kdj_tf_consensus_bullish',
        'kdj_tf_consensus_bearish'
    ]
    
    for feature in test_features:
        if feature in all_features.columns:
            feature_data = all_features[feature]
            print(f"  {feature}:")
            print(f"    Type: {type(feature_data)}")
            if isinstance(feature_data, pd.DataFrame):
                print(f"    Shape: {feature_data.shape}")
                print(f"    Columns: {list(feature_data.columns)}")
            elif isinstance(feature_data, pd.Series):
                print(f"    Length: {len(feature_data)}")
                print(f"    Dtype: {feature_data.dtype}")
            print()
    
    # Summary
    print("📊 SUMMARY:")
    print("-" * 20)
    if dataframe_features:
        print(f"❌ ISSUE CONFIRMED: {len(dataframe_features)} features are DataFrames")
        print("   This will cause XGBoost to fail with 'DataFrame' object has no attribute 'dtype'")
        print("   Solution: Convert DataFrames to Series using pd.concat().sum(axis=1)")
    else:
        print("✅ NO ISSUE: All features are Series")
    
    return dataframe_features, series_features, other_types


def test_xgboost_compatibility():
    """Test if features are compatible with XGBoost."""
    
    print("\n🧪 TESTING XGBOOST COMPATIBILITY")
    print("=" * 60)
    
    try:
        import xgboost as xgb
        print("✅ XGBoost available")
    except ImportError:
        print("❌ XGBoost not available")
        return False
    
    # Generate features
    data = pd.read_csv("data_NASDAQ_CRWD_2y_1h.csv")
    if 'timestamp' in data.columns:
        data['timestamp'] = pd.to_datetime(data['timestamp'])
        data = data.set_index('timestamp')
    
    feature_engine = AdvancedDirectionalFeatures()
    kdj_features = feature_engine.create_multi_timeframe_kdj_indicators(data)
    data_with_kdj = pd.concat([data, kdj_features], axis=1)
    consensus_features = feature_engine.create_multi_timeframe_kdj_consensus_features(data_with_kdj)
    data_with_consensus = pd.concat([data_with_kdj, consensus_features], axis=1)
    advanced_features = feature_engine.create_advanced_directional_features(data_with_consensus)
    
    all_features = pd.concat([kdj_features, consensus_features, advanced_features], axis=1)
    
    # Test XGBoost compatibility
    print("Testing XGBoost DMatrix creation...")
    
    try:
        # Filter to only Series features
        series_features = []
        for col in all_features.columns:
            if isinstance(all_features[col], pd.Series):
                series_features.append(col)
        
        X = all_features[series_features].dropna()
        y = np.random.randn(len(X))  # Dummy target
        
        print(f"Using {len(series_features)} Series features")
        print(f"Data shape: {X.shape}")
        
        # Test DMatrix creation
        dmatrix = xgb.DMatrix(X, label=y)
        print("✅ XGBoost DMatrix created successfully!")
        
        return True
        
    except Exception as e:
        print(f"❌ XGBoost DMatrix creation failed: {e}")
        return False


if __name__ == "__main__":
    print("🔧 DATAFRAME ISSUE DIAGNOSTIC")
    print("=" * 60)
    print()
    
    # Run diagnostics
    dataframe_features, series_features, other_types = diagnose_feature_types()
    xgboost_ok = test_xgboost_compatibility()
    
    print("\n" + "=" * 60)
    print("🎯 DIAGNOSTIC COMPLETE")
    print("=" * 60)
    
    if dataframe_features:
        print("❌ ISSUE FOUND: DataFrame features detected")
        print("   Next step: Apply the fix using _ensure_series() helper")
    else:
        print("✅ NO ISSUE: All features are Series")
    
    if xgboost_ok:
        print("✅ XGBoost compatibility: OK")
    else:
        print("❌ XGBoost compatibility: FAILED")
    
    print("\nReady to proceed with fix!")
