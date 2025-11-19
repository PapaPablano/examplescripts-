#!/usr/bin/env python3
"""
Investigate kdj_tf_bullish_count DataFrame Issue

The specific issue: kdj_tf_bullish_count is selected as a feature but X[col] returns a DataFrame.
"""

import pandas as pd
import numpy as np
from main_production_system.core.advanced_directional_features import AdvancedDirectionalFeatures


def investigate_kdj_tf_bullish_count():
    """Investigate the specific kdj_tf_bullish_count issue."""
    
    print("🔍 INVESTIGATING kdj_tf_bullish_count ISSUE")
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
    
    # Get feature columns
    feature_cols = [col for col in full_data.columns 
                   if col not in ['open', 'high', 'low', 'close', 'volume', 'timestamp', 'target']]
    X = full_data[feature_cols]
    
    print(f"Total features: {len(feature_cols)}")
    print(f"X shape: {X.shape}")
    print()
    
    # Check for kdj_tf_bullish_count specifically
    print("1. Checking for kdj_tf_bullish_count...")
    
    if 'kdj_tf_bullish_count' in X.columns:
        print("   ✅ kdj_tf_bullish_count found in columns")
        feature_data = X['kdj_tf_bullish_count']
        print(f"   Type: {type(feature_data)}")
        print(f"   Shape: {feature_data.shape}")
        
        if isinstance(feature_data, pd.DataFrame):
            print("   ❌ It's a DataFrame!")
            print(f"   Columns: {list(feature_data.columns)}")
            print(f"   First few rows:")
            print(feature_data.head())
        else:
            print("   ✅ It's a Series")
            print(f"   Length: {len(feature_data)}")
            print(f"   Dtype: {feature_data.dtype}")
    else:
        print("   ❌ kdj_tf_bullish_count not found in columns")
    
    print()
    
    # Check for similar column names
    print("2. Checking for similar column names...")
    
    similar_cols = [col for col in X.columns if 'bullish_count' in col.lower()]
    print(f"   Columns with 'bullish_count': {similar_cols}")
    
    for col in similar_cols:
        feature_data = X[col]
        print(f"   {col}: {type(feature_data)} - {feature_data.shape}")
    
    print()
    
    # Check for columns that might be DataFrames
    print("3. Checking all columns for DataFrames...")
    
    dataframe_cols = []
    for col in X.columns:
        if isinstance(X[col], pd.DataFrame):
            dataframe_cols.append((col, X[col].shape))
    
    if dataframe_cols:
        print(f"   ❌ Found {len(dataframe_cols)} DataFrame columns:")
        for col, shape in dataframe_cols:
            print(f"      {col}: {shape}")
            print(f"         Columns: {list(X[col].columns)}")
    else:
        print("   ✅ No DataFrame columns found")
    
    print()
    
    # Check if there are duplicate column names
    print("4. Checking for duplicate column names...")
    
    column_counts = {}
    for col in X.columns:
        column_counts[col] = column_counts.get(col, 0) + 1
    
    duplicates = {col: count for col, count in column_counts.items() if count > 1}
    
    if duplicates:
        print(f"   ❌ Found {len(duplicates)} duplicate column names:")
        for col, count in duplicates.items():
            print(f"      {col}: appears {count} times")
    else:
        print("   ✅ No duplicate column names")
    
    print()
    
    # Check the specific issue with indexing
    print("5. Testing the specific indexing issue...")
    
    try:
        # This is what's failing in the Advanced ensemble
        col = 'kdj_tf_bullish_count'
        if col in X.columns:
            print(f"   Testing X['{col}']...")
            result = X[col]
            print(f"   Result type: {type(result)}")
            print(f"   Result shape: {result.shape}")
            
            # Try to access .dtype
            try:
                dtype = result.dtype
                print(f"   Dtype: {dtype}")
            except Exception as e:
                print(f"   ❌ Error accessing .dtype: {e}")
                
                # If it's a DataFrame, try to get the first column
                if isinstance(result, pd.DataFrame):
                    print(f"   Trying result.iloc[:, 0].dtype...")
                    first_col = result.iloc[:, 0]
                    print(f"   First column type: {type(first_col)}")
                    print(f"   First column dtype: {first_col.dtype}")
        
    except Exception as e:
        print(f"   ❌ Error in indexing test: {e}")
    
    return dataframe_cols, duplicates


if __name__ == "__main__":
    print("🔧 kdj_tf_bullish_count INVESTIGATION")
    print("=" * 60)
    print()
    
    dataframe_cols, duplicates = investigate_kdj_tf_bullish_count()
    
    print("\n" + "=" * 60)
    print("🎯 INVESTIGATION COMPLETE")
    print("=" * 60)
    
    if dataframe_cols:
        print("❌ ISSUE FOUND: DataFrame columns detected")
        print("   This explains why X[col] returns a DataFrame")
    else:
        print("✅ NO DATAFRAME COLUMNS: All columns are Series")
    
    if duplicates:
        print("❌ DUPLICATE COLUMNS: This could cause indexing issues")
    else:
        print("✅ NO DUPLICATES: Column names are unique")
    
    print("\nThis should reveal the root cause!")
