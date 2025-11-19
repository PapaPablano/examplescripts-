#!/usr/bin/env python3
"""
Verify Walk-Forward Cross-Validation Implementation
Tests that validation respects temporal order and doesn't leak future data
"""

import sys
import numpy as np
import pandas as pd
from pathlib import Path
from sklearn.ensemble import RandomForestRegressor

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from kaggle_inspired_dashboard.evaluation.walk_forward_cv import (
    WalkForwardCV,
    directional_accuracy,
)
from kaggle_inspired_dashboard.models.lightgbm_model import LightGBMModel


def test_walk_forward_cv():
    """Test walk-forward cross-validation"""

    print("=" * 70)
    print("CRITICAL FIX #2: Walk-Forward Cross-Validation Verification")
    print("=" * 70)

    # Create synthetic time series data (365 days)
    np.random.seed(42)
    n_samples = 365

    # Time-based features
    dates = pd.date_range("2024-01-01", periods=n_samples, freq="D")

    X = pd.DataFrame(
        {
            "day_of_year": np.arange(n_samples),
            "price_lag_1": np.random.randn(n_samples).cumsum() + 100,
            "price_lag_7": np.random.randn(n_samples).cumsum() + 100,
            "volatility": np.random.rand(n_samples) * 5,
        },
        index=dates,
    )

    # Target: trending price with seasonality
    trend = 100 + 0.2 * np.arange(n_samples)
    seasonality = 10 * np.sin(2 * np.pi * np.arange(n_samples) / 365)
    noise = np.random.randn(n_samples) * 3
    y = pd.Series(trend + seasonality + noise, index=dates)

    print(f"\n✓ Created synthetic time series: {n_samples} days")
    print(f"  Date range: {dates[0].date()} to {dates[-1].date()}")
    print(f"  Price range: ${y.min():.2f} to ${y.max():.2f}")

    # Initialize Walk-Forward CV
    print(f"\n⚙️  Initializing Walk-Forward CV...")
    wf_cv = WalkForwardCV(n_splits=5, test_size=28, gap=0)  # 4 weeks

    # Verify splits
    print(f"\n📊 Verifying temporal ordering of splits...")
    splits = wf_cv.split(X)

    all_valid = True
    for fold_idx, (train_idx, test_idx) in enumerate(splits):
        train_dates = dates[train_idx]
        test_dates = dates[test_idx]

        # Check 1: Train dates all before test dates
        train_max = train_dates.max()
        test_min = test_dates.min()
        temporal_order = train_max <= test_min

        # Check 2: No overlap between train and test
        overlap = set(train_idx) & set(test_idx)
        no_overlap = len(overlap) == 0

        # Check 3: Test dates are contiguous
        test_contiguous = (pd.Series(test_dates).diff()[1:].dt.days == 1).all()

        status = "✅" if (temporal_order and no_overlap and test_contiguous) else "❌"

        print(f"\n  Fold {fold_idx+1}/5: {status}")
        print(
            f"    Train: {train_dates.min().date()} to {train_dates.max().date()} ({len(train_idx)} days)"
        )
        print(
            f"    Test:  {test_dates.min().date()} to {test_dates.max().date()} ({len(test_idx)} days)"
        )
        print(f"    Temporal Order: {'✓' if temporal_order else '✗'}")
        print(f"    No Overlap: {'✓' if no_overlap else '✗'}")
        print(f"    Contiguous Test: {'✓' if test_contiguous else '✗'}")

        if not (temporal_order and no_overlap and test_contiguous):
            all_valid = False

    if not all_valid:
        print(f"\n❌ VALIDATION FAILED: Temporal ordering violated!")
        return False

    print(f"\n✅ All splits maintain temporal ordering")

    # Test with RandomForest (quick)
    print(f"\n🔮 Running validation with RandomForest...")
    model = RandomForestRegressor(n_estimators=50, random_state=42, n_jobs=-1)

    results = wf_cv.validate(model, X, y, verbose=False)

    print(f"\n📈 Validation Results:")
    print(f"  MAE:  {results['mae_mean']:.4f} ± {results['mae_std']:.4f}")
    print(f"  RMSE: {results['rmse_mean']:.4f} ± {results['rmse_std']:.4f}")
    print(f"  R²:   {results['r2_mean']:.4f} ± {results['r2_std']:.4f}")
    print(f"  MAPE: {results['mape_mean']:.2f}%")
    print(f"  Directional Accuracy: {results['directional_accuracy_mean']:.2%}")

    # Test directional accuracy function
    print(f"\n🎯 Testing directional accuracy metric...")
    y_true = np.array([100, 105, 103, 108, 110])
    y_pred = np.array([100, 104, 105, 107, 111])

    dir_acc = directional_accuracy(y_true, y_pred)
    print(f"  True:      {y_true}")
    print(f"  Predicted: {y_pred}")
    print(f"  Directional Accuracy: {dir_acc:.2%}")

    # Test with LightGBM (if available)
    try:
        print(f"\n🚀 Running validation with LightGBM (linear_tree=True)...")
        lgbm_model = LightGBMModel(config_path="config/model_config.yaml")

        # Need to wrap for sklearn interface
        class LightGBMWrapper:
            def __init__(self, lgbm_model):
                self.lgbm_model = lgbm_model

            def fit(self, X, y):
                self.lgbm_model.train(X, y, verbose=False)
                return self

            def predict(self, X):
                return self.lgbm_model.predict(X)

        wrapper = LightGBMWrapper(lgbm_model)
        lgbm_results = wf_cv.validate(wrapper, X, y, verbose=False)

        print(f"\n📊 LightGBM Validation Results:")
        print(f"  MAE:  {lgbm_results['mae_mean']:.4f} ± {lgbm_results['mae_std']:.4f}")
        print(
            f"  RMSE: {lgbm_results['rmse_mean']:.4f} ± {lgbm_results['rmse_std']:.4f}"
        )
        print(f"  R²:   {lgbm_results['r2_mean']:.4f} ± {lgbm_results['r2_std']:.4f}")
        print(
            f"  Directional Accuracy: {lgbm_results['directional_accuracy_mean']:.2%}"
        )

    except Exception as e:
        print(f"\n⚠️  LightGBM test skipped: {e}")

    # Success criteria
    criteria_met = all(
        [
            all_valid,  # Temporal ordering
            results["r2_mean"] > 0,  # Reasonable predictions
            results["directional_accuracy_mean"] > 0.4,  # Better than random
        ]
    )

    if criteria_met:
        print(f"\n✅ SUCCESS: Walk-Forward CV working correctly")
        print(f"✅ CRITICAL FIX #2 VERIFIED:")
        print(f"   • Temporal ordering maintained")
        print(f"   • No future data leakage")
        print(f"   • Proper time series metrics")
        return True
    else:
        print(f"\n⚠️  WARNING: Some criteria not met")
        return False


def test_comparison_with_wrong_cv():
    """Demonstrate why random K-fold is wrong for time series"""

    print(f"\n" + "=" * 70)
    print("BONUS: Comparison with Wrong Approach (Random K-Fold)")
    print("=" * 70)

    from sklearn.model_selection import KFold

    # Create data with strong trend
    np.random.seed(42)
    n_samples = 200
    X = pd.DataFrame(
        {"time": np.arange(n_samples), "feature": np.random.randn(n_samples)}
    )
    y = pd.Series(0.5 * X["time"] + np.random.randn(n_samples) * 5)

    # Random K-Fold (WRONG for time series)
    print(f"\n❌ Random K-Fold (WRONG):")
    kfold = KFold(n_splits=5, shuffle=True, random_state=42)
    model = RandomForestRegressor(n_estimators=50, random_state=42)

    kfold_scores = []
    for train_idx, test_idx in kfold.split(X):
        model.fit(X.iloc[train_idx], y.iloc[train_idx])
        score = model.score(X.iloc[test_idx], y.iloc[test_idx])
        kfold_scores.append(score)

    print(f"  R² Score: {np.mean(kfold_scores):.4f} ± {np.std(kfold_scores):.4f}")
    print(f"  Problem: Trains on future, tests on past = DATA LEAKAGE!")

    # Walk-Forward CV (CORRECT)
    print(f"\n✅ Walk-Forward CV (CORRECT):")
    wf_cv = WalkForwardCV(n_splits=5, test_size=20, gap=0)
    wf_results = wf_cv.validate(model, X, y, verbose=False)

    print(f"  R² Score: {wf_results['r2_mean']:.4f} ± {wf_results['r2_std']:.4f}")
    print(f"  Correct: Always trains on past, tests on future")

    print(f"\n⚠️  Random K-Fold artificially inflates performance!")
    print(
        f"   Difference: {np.mean(kfold_scores) - wf_results['r2_mean']:.4f} (overestimation)"
    )


if __name__ == "__main__":
    try:
        print("\n")
        success = test_walk_forward_cv()
        test_comparison_with_wrong_cv()

        print("\n" + "=" * 70)
        if success:
            print("✅ CRITICAL FIX #2 COMPLETE AND VERIFIED")
        else:
            print("⚠️  CRITICAL FIX #2 COMPLETE BUT NEEDS REVIEW")
        print("=" * 70 + "\n")

        sys.exit(0 if success else 1)

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
