#!/usr/bin/env python3
"""
Example: Using LightGBM with Walk-Forward CV
Combines Critical Fix #1 (linear_tree=True) and Fix #2 (Walk-Forward CV)
"""

import sys
import numpy as np
import pandas as pd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from kaggle_inspired_dashboard.models.lightgbm_model import LightGBMModel
from kaggle_inspired_dashboard.evaluation import WalkForwardCV


def main():
    """Example combining both critical fixes"""

    print("=" * 70)
    print("Example: LightGBM (linear_tree=True) + Walk-Forward CV")
    print("=" * 70)

    # Create realistic stock price data
    np.random.seed(42)
    n_samples = 500
    dates = pd.date_range("2023-01-01", periods=n_samples, freq="D")

    # Features: lag prices, technical indicators
    base_price = 100
    returns = np.random.randn(n_samples) * 0.02
    prices = base_price * np.exp(returns.cumsum())

    X = pd.DataFrame(
        {
            "time_idx": np.arange(n_samples),
            "price_lag_1": np.roll(prices, 1),
            "price_lag_5": np.roll(prices, 5),
            "returns_lag_1": np.roll(returns, 1),
            "sma_20": pd.Series(prices).rolling(20).mean(),
            "volatility": pd.Series(returns).rolling(20).std(),
        },
        index=dates,
    )

    y = pd.Series(prices, index=dates, name="price")

    # Remove NaN from rolling calculations
    X = X.iloc[20:]
    y = y.iloc[20:]

    print(f"\n📊 Dataset:")
    print(f"  Size: {len(X)} trading days")
    print(f"  Date Range: {X.index[0].date()} to {X.index[-1].date()}")
    print(f"  Price Range: ${y.min():.2f} to ${y.max():.2f}")
    print(f"  Features: {list(X.columns)}")

    # Initialize LightGBM with linear_tree=True (Fix #1)
    print(f"\n🚀 Initializing LightGBM (linear_tree=True)...")
    lgbm_model = LightGBMModel(config_path="config/model_config.yaml")

    # Wrap for sklearn compatibility
    class LightGBMWrapper:
        def __init__(self, lgbm_model):
            self.lgbm_model = lgbm_model

        def fit(self, X, y):
            self.lgbm_model.train(X, y, verbose=False)
            return self

        def predict(self, X):
            return self.lgbm_model.predict(X)

    wrapper = LightGBMWrapper(lgbm_model)

    # Initialize Walk-Forward CV (Fix #2)
    print(f"\n📈 Setting up Walk-Forward Cross-Validation...")
    wf_cv = WalkForwardCV(
        n_splits=5, test_size=28, gap=1  # 4 weeks  # 1-day gap to prevent leakage
    )

    # Run validation
    print(f"\n⚙️  Running walk-forward validation (this may take a minute)...")
    results = wf_cv.validate(wrapper, X, y, verbose=True)

    # Display results
    print(f"\n" + "=" * 70)
    print(f"VALIDATION RESULTS")
    print(f"=" * 70)
    print(f"\n📊 Regression Metrics:")
    print(f"  MAE:  {results['mae_mean']:.4f} ± {results['mae_std']:.4f}")
    print(f"  RMSE: {results['rmse_mean']:.4f} ± {results['rmse_std']:.4f}")
    print(f"  R²:   {results['r2_mean']:.4f} ± {results['r2_std']:.4f}")
    print(f"  MAPE: {results['mape_mean']:.2f}%")

    print(f"\n🎯 Trading Metrics:")
    print(f"  Directional Accuracy: {results['directional_accuracy_mean']:.2%}")

    if results["directional_accuracy_mean"] > 0.5:
        print(f"  ✅ Model predicts trend direction better than random!")
    else:
        print(f"  ⚠️  Model struggles with direction (random walk data)")

    # Train final model on all data
    print(f"\n🎓 Training final model on all data...")
    lgbm_model.train(X, y, verbose=False)

    # Show feature importance
    print(f"\n🎯 Feature Importance (Top 5):")
    importance_df = lgbm_model.get_feature_importance()
    for i, (idx, row) in enumerate(importance_df.head(5).iterrows(), 1):
        print(f"  {i}. {row['feature']:20s} {row['importance']:10.0f}")

    # Make prediction on future
    print(f"\n🔮 Making prediction for next day...")
    last_row = X.iloc[[-1]]
    prediction = lgbm_model.predict(last_row)[0]
    actual_last = y.iloc[-1]

    print(f"  Last Price:  ${actual_last:.2f}")
    print(f"  Predicted:   ${prediction:.2f}")
    print(f"  Change:      {((prediction - actual_last) / actual_last * 100):+.2f}%")

    print(f"\n" + "=" * 70)
    print(f"✅ Example Complete!")
    print(f"✅ Fix #1 (linear_tree=True): Enables extrapolation")
    print(f"✅ Fix #2 (Walk-Forward CV): Prevents data leakage")
    print(f"=" * 70)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
