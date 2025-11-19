"""
Test the train_with_all_fixes function
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from kaggle_inspired_dashboard.models.train_ensemble import train_with_all_fixes


def test_train_with_all_fixes():
    """Test training with all critical fixes integrated"""

    print("\n" + "=" * 70)
    print("TESTING: train_with_all_fixes()")
    print("=" * 70)

    # Create synthetic dataset (time series)
    np.random.seed(42)
    n = 200

    # Create features
    dates = pd.date_range("2023-01-01", periods=n, freq="D")

    # Generate synthetic price with trend + seasonality
    t = np.arange(n)
    close_price = (
        100 + 0.5 * t + 10 * np.sin(2 * np.pi * t / 30) + np.random.randn(n) * 2
    )

    # Create feature DataFrame with proper Series
    close_series = pd.Series(close_price, index=dates)

    df = pd.DataFrame(
        {
            "Close": close_series,
            "lag_1": close_series.shift(1),
            "lag_2": close_series.shift(2),
            "lag_3": close_series.shift(3),
            "lag_7": close_series.shift(7),
            "lag_14": close_series.shift(14),
            "rolling_mean_7": close_series.rolling(7).mean(),
            "rolling_std_7": close_series.rolling(7).std(),
        }
    )

    # Drop NaN
    df = df.dropna()

    print(f"\nDataset created:")
    print(f"  Shape: {df.shape}")
    print(f"  Columns: {list(df.columns)}")
    print(f"  Date range: {df.index[0]} to {df.index[-1]}")

    # Train with all fixes
    results = train_with_all_fixes(
        df_features=df,
        target_col="Close",
        test_size=28,  # M5 standard
        n_splits=3,  # Fewer splits for speed
    )

    # Verify results
    print("\n" + "=" * 70)
    print("VERIFICATION RESULTS")
    print("=" * 70)

    assert "lgb_model" in results, "❌ Missing lgb_model"
    print("✅ LightGBM model returned")

    assert "direct_forecaster" in results, "❌ Missing direct_forecaster"
    print("✅ Direct forecaster returned")

    assert "cv_results" in results, "❌ Missing cv_results"
    print("✅ CV results returned")

    assert "drift_detector" in results, "❌ Missing drift_detector"
    print("✅ Drift detector returned")

    # Check CV results
    cv_results = results["cv_results"]
    print(f"\n📊 CV Performance:")
    print(f"   MAE: {cv_results['mae_mean']:.4f}")
    print(f"   MAPE: {cv_results['mape_mean']:.2f}%")
    print(f"   Dir Acc: {cv_results['directional_accuracy_mean']:.2%}")

    # Check direct forecaster
    forecaster = results["direct_forecaster"]
    print(f"\n📈 Direct Forecaster:")
    print(f"   Models trained: {len(forecaster.models)}")
    print(f"   Horizons: t+1 to t+{max(forecaster.horizons)}")

    # Test predictions
    print(f"\n🔮 Testing Predictions:")

    # Single-step prediction (LightGBM)
    X_test = df.drop("Close", axis=1).iloc[-1:]
    lgb_pred = results["lgb_model"].predict(X_test)
    print(f"   LightGBM (t+1): {lgb_pred[0]:.2f}")

    # Multi-horizon predictions (Direct Forecaster)
    multi_preds = forecaster.predict(X_test)
    print(f"   Direct t+1: {multi_preds[1][0]:.2f}")
    print(f"   Direct t+7: {multi_preds[7][0]:.2f}")
    print(f"   Direct t+28: {multi_preds[28][0]:.2f}")

    # Test drift detection
    print(f"\n🔍 Testing Drift Detection:")
    X = df.drop("Close", axis=1)
    drift_report = results["drift_detector"].detect_data_drift(
        X.iloc[-50:], target_column="Close"
    )
    print(f"   Drift detected: {drift_report['dataset_drift']}")
    print(f"   Drifted features: {drift_report['n_drifted_features']}")

    print("\n" + "=" * 70)
    print("✅ ALL TESTS PASSED - train_with_all_fixes() WORKING")
    print("=" * 70)

    return results


if __name__ == "__main__":
    results = test_train_with_all_fixes()
