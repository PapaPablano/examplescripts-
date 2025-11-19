#!/usr/bin/env python3
"""
Verify LightGBM linear_tree=True configuration
Tests that the model can extrapolate beyond training range
"""

import sys
import numpy as np
import pandas as pd
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from kaggle_inspired_dashboard.models.lightgbm_model import LightGBMModel


def test_lightgbm_extrapolation():
    """Test that LightGBM can extrapolate with linear_tree=True"""

    print("=" * 60)
    print("CRITICAL FIX #1: LightGBM linear_tree=True Verification")
    print("=" * 60)

    # Create synthetic time series data
    # Training: time 0-100, values increase linearly
    np.random.seed(42)
    train_size = 100

    X_train = pd.DataFrame(
        {
            "time": np.arange(train_size),
            "lag_1": np.arange(train_size) + np.random.normal(0, 1, train_size),
            "lag_2": np.arange(train_size) + np.random.normal(0, 1, train_size),
        }
    )

    # Target: linear trend (y = 2*time + 10)
    y_train = 2 * X_train["time"] + 10 + np.random.normal(0, 2, train_size)

    print(f"\n✓ Created training data: {train_size} samples")
    print(f"  Training time range: 0 to {train_size-1}")
    print(f"  Training value range: {y_train.min():.2f} to {y_train.max():.2f}")

    # Initialize and train model
    print("\n⚙️  Initializing LightGBM model...")
    model = LightGBMModel(config_path="config/model_config.yaml")

    print("\n📊 Training model...")
    model.train(X_train, y_train, verbose=False)

    # Test extrapolation: time 100-110 (beyond training range)
    test_size = 10
    X_test = pd.DataFrame(
        {
            "time": np.arange(train_size, train_size + test_size),
            "lag_1": np.arange(train_size, train_size + test_size),
            "lag_2": np.arange(train_size, train_size + test_size),
        }
    )

    # Expected values (continue linear trend)
    y_expected = 2 * X_test["time"] + 10

    print(f"\n🔮 Testing extrapolation beyond training range...")
    print(f"  Test time range: {train_size} to {train_size + test_size - 1}")
    print(f"  Expected value range: {y_expected.min():.2f} to {y_expected.max():.2f}")

    # Make predictions
    y_pred = model.predict(X_test)

    print(f"\n📈 Prediction Results:")
    print(f"  Predicted value range: {y_pred.min():.2f} to {y_pred.max():.2f}")

    # Calculate error
    mae = np.mean(np.abs(y_pred - y_expected))
    mape = np.mean(np.abs((y_pred - y_expected) / y_expected)) * 100

    print(f"\n📊 Extrapolation Performance:")
    print(f"  Mean Absolute Error (MAE): {mae:.2f}")
    print(f"  Mean Absolute Percentage Error (MAPE): {mape:.2f}%")

    # Feature importance
    print(f"\n🎯 Feature Importance (top 3):")
    importance_df = model.get_feature_importance()
    for idx, row in importance_df.head(3).iterrows():
        print(f"  {row['feature']}: {row['importance']:.0f}")

    # Success criteria
    if mape < 10:
        print(f"\n✅ SUCCESS: Model extrapolates well (MAPE < 10%)")
        print(f"✅ CRITICAL FIX #1 VERIFIED: linear_tree=True working correctly")
        return True
    else:
        print(f"\n⚠️  WARNING: High extrapolation error (MAPE = {mape:.2f}%)")
        print(f"   This may indicate linear_tree is not properly configured")
        return False


if __name__ == "__main__":
    try:
        success = test_lightgbm_extrapolation()
        print("\n" + "=" * 60)
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
