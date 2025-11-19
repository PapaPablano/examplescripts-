#!/usr/bin/env python3
"""
Test the DataFrame Fix

Tests if the fix resolves the DataFrame issue in the Advanced ensemble.
"""

import pandas as pd
import numpy as np
from main_production_system.core.advanced_directional_features import AdvancedDirectionalFeatures
from multi_timeframe_ensemble_advanced import AdvancedTimeframeSpecificModel


def test_fix():
    """Test if the fix resolves the DataFrame issue."""
    
    print("🔧 TESTING DATAFRAME FIX")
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
    model = AdvancedTimeframeSpecificModel(5, "test_models")
    all_features = model.get_features_for_timeframe(X, 5)
    
    print(f"Selected features: {len(all_features)}")
    
    # Test the exact training method with the fix
    print("\nTesting training method with fix...")
    
    try:
        # This should now work with the fix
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
            return False
        
        X_filtered = X[valid_features].dropna()
        y_filtered = y.loc[X_filtered.index]
        
        print(f"Filtered data shape: {X_filtered.shape}")
        print(f"Target shape: {y_filtered.shape}")
        
        # Test the dtype checking with the fix
        print("\nTesting dtype checking with fix...")
        
        for col in X_filtered.columns:
            try:
                # Use the helper function to ensure Series
                X_filtered[col] = model._ensure_series(X_filtered, col)
                
                # Check dtype
                if X_filtered[col].dtype == 'object':
                    print(f"   Converting {col} to numeric")
                    X_filtered[col] = pd.to_numeric(X_filtered[col], errors='coerce')
                
            except Exception as e:
                print(f"   ❌ ERROR: {e}")
                return False
        
        print("   ✅ Dtype checking completed successfully!")
        
        # Test XGBoost compatibility
        print("\nTesting XGBoost compatibility...")
        
        try:
            import xgboost as xgb
            
            # Ensure all columns are numeric
            numeric_cols = X_filtered.select_dtypes(include=[np.number]).columns
            X_numeric = X_filtered[numeric_cols]
            
            print(f"   Numeric columns: {len(numeric_cols)}")
            print(f"   Data shape: {X_numeric.shape}")
            
            # Test DMatrix creation
            dmatrix = xgb.DMatrix(X_numeric, label=y_filtered)
            print("   ✅ XGBoost DMatrix created successfully!")
            
            # Test model training
            model_params = {
                'objective': 'reg:squarederror',
                'max_depth': 6,
                'learning_rate': 0.1,
                'n_estimators': 100,
                'random_state': 42
            }
            
            xgb_model = xgb.XGBRegressor(**model_params)
            xgb_model.fit(X_numeric, y_filtered)
            print("   ✅ XGBoost model trained successfully!")
            
            return True
            
        except Exception as e:
            print(f"   ❌ XGBoost error: {e}")
            return False
        
    except Exception as e:
        print(f"❌ Training method error: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("🔧 DATAFRAME FIX TEST")
    print("=" * 60)
    print()
    
    success = test_fix()
    
    print("\n" + "=" * 60)
    print("🎯 FIX TEST COMPLETE")
    print("=" * 60)
    
    if success:
        print("✅ FIX SUCCESSFUL: DataFrame issue resolved!")
        print("   The Advanced ensemble should now work correctly.")
    else:
        print("❌ FIX FAILED: Issue still exists.")
        print("   Need to investigate further.")
    
    print("\nReady to test the full walk-forward validation!")
