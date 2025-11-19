#!/usr/bin/env python3
"""
Training script with all optimizations enabled:
- Holdout validation (80/20 split)
- Optuna hyperparameter tuning
- Bootstrap confidence intervals
- Warm-up optimization (max_window=45 for <10% loss)
- GPU acceleration (if CUDA available)
- PCA dimensionality reduction (95% variance)
"""

import sys
from pathlib import Path
import argparse

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import yfinance as yf
import numpy as np
import pandas as pd
from core.wave_detection.ultimate_feature_engineer import UltimateFeatureEngineer
from core.model_manager import train_model
from main_production_system.dashboard.utils.chart_service import (
    generate_stylized_predictions,
)


def run_optimized_training(
    symbol: str = "AAPL",
    max_window: int = 45,
    tune_hyperparams: bool = False,
    n_trials: int = 50,
    period: str = "3mo",
    interval: str = "1h",
    use_pca: bool = False,
    use_gpu: bool = False,
) -> dict:
    """
    Run optimized training workflow with all enhancements.

    Args:
        symbol: Stock symbol to train on
        max_window: Warm-up rows to exclude
        tune_hyperparams: Enable Optuna tuning
        n_trials: Number of Optuna trials
        period: yfinance period string
        interval: yfinance interval string
        use_pca: Enable PCA dimensionality reduction
        use_gpu: Enable GPU acceleration (if CUDA available)

    Returns:
        dict with: fig, test_mse, cv_mse, model, scaler, pca, train_rows, test_rows
    """
    print("=" * 80)
    print("🚀 OPTIMIZED TRAINING WORKFLOW")
    print("=" * 80)
    print(f"Symbol: {symbol}")
    print(f"Period: {period}, Interval: {interval}")
    print(f"Max Window: {max_window} (warm-up optimization for <10% loss)")
    print(f"Hyperparameter Tuning: {'Enabled' if tune_hyperparams else 'Disabled'}")
    print(f"PCA: {'Enabled' if use_pca else 'Disabled'}")
    print(f"GPU: {'Enabled' if use_gpu else 'Disabled'}")
    print("=" * 80)
    print()

    # Ensure outputs directory
    outputs_dir = project_root / "outputs"
    outputs_dir.mkdir(exist_ok=True)

    # === STEP 1: Fetch Data ===
    print("📥 Step 1/5: Fetching market data...")
    df = yf.download(symbol, period=period, interval=interval, progress=False)

    if df is None or df.empty:
        raise ValueError(f"No data fetched for {symbol}")

    # Flatten MultiIndex columns if present
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.droplevel(1)
    df.columns = [c.lower() for c in df.columns]

    print(f"   ✅ Downloaded {len(df)} rows")
    print()

    # === STEP 2: Feature Engineering with NaN Reporting ===
    print("🔧 Step 2/5: Engineering features (with NaN reporting)...")
    engineer = UltimateFeatureEngineer(enable_nan_report=True)
    features = engineer.create_features(df)

    print(f"   ✅ Created {features.shape[1]} features from {features.shape[0]} rows")
    print()

    # === STEP 3: Create Target ===
    print("🎯 Step 3/5: Creating target (next-period returns)...")
    target = df["close"].pct_change().shift(-1).fillna(0)
    print(f"   ✅ Target created (mean: {target.mean():.6f}, std: {target.std():.6f})")
    print()

    # === STEP 4: Train with Optimizations ===
    print("🏋️  Step 4/5: Training with optimizations...")
    print(f"   - Holdout validation: 80/20 split")
    print(f"   - Warm-up exclusion: {max_window} rows")
    print(f"   - L2 regularization: alpha=0.1")
    if tune_hyperparams:
        print(f"   - Optuna tuning: {n_trials} trials")
    print()

    result = train_model(
        features,
        target,
        max_window=max_window,
        holdout_ratio=0.2,
        tune_hyperparams=tune_hyperparams,
        n_trials=n_trials,
        use_pca=use_pca,
        use_gpu=use_gpu,
    )

    # Extract results
    model = result["model"]
    test_mse = result["test_mse"]
    test_rmse = result["test_rmse"]
    cv_mse = result["cv_mse"]
    train_rows = result["train_rows"]
    test_rows = result["test_rows"]
    warmup = result["warmup"]

    print()
    print("=" * 80)
    print("📊 TRAINING RESULTS")
    print("=" * 80)
    print(f"Training rows: {train_rows}")
    print(f"Test rows: {test_rows}")
    print(f"Warm-up ignored: {warmup} rows")
    print(
        f"Total data used: {train_rows + test_rows} / {len(features)} ({(train_rows + test_rows)/len(features)*100:.1f}%)"
    )
    print()
    print(f"CV MSE (TimeSeriesSplit): {cv_mse:.8f}" if cv_mse else "CV MSE: N/A")
    print(f"Holdout Test MSE: {test_mse:.8f}")
    print(f"Holdout Test RMSE: {test_rmse:.8f}")
    print()

    # Overfitting check
    if cv_mse and test_mse > cv_mse * 1.5:
        print("⚠️  WARNING: Potential overfitting detected (test_mse >> cv_mse)")
        print("   Consider increasing L2 regularization or reducing model complexity")
    elif test_mse < 0.0001:
        print("✅ EXCELLENT: Test MSE < 0.0001 (well-generalized model)")
    elif test_mse < 0.0005:
        print("✅ GOOD: Test MSE < 0.0005 (acceptable generalization)")
    elif test_mse < 0.001:
        print("⚠️  FAIR: Test MSE < 0.001 (consider tuning for better performance)")
    else:
        print("❌ POOR: Test MSE >= 0.001 (significant overfitting or poor fit)")
        print("   Action: Enable hyperparameter tuning or add more regularization")

    print("=" * 80)
    print()

    # === STEP 5: Visualization with Bootstrap CI ===
    print(
        "📈 Step 5/5: Generating visualization with bootstrap confidence intervals..."
    )

    # Get predictions on test set
    X_test = result["X_test"]
    y_test = result["y_test"]
    test_preds = model.predict(X_test)

    # Generate chart with bootstrap CI
    fig = generate_stylized_predictions(
        df,
        features,
        test_preds,
        ignored_rows=max_window,
        actuals=y_test,
        bootstrap_ci=True,
        n_bootstrap=100,
        confidence_level=0.95,
    )

    output_path = outputs_dir / "optimized_training_results.html"
    fig.write_html(str(output_path))

    print(f"   ✅ Chart saved: {output_path}")
    print(f"   📊 Bootstrap 95% CI computed (100 samples)")
    print()

    # Summary
    print("=" * 80)
    print("🎉 WORKFLOW COMPLETE")
    print("=" * 80)
    print(f"Test MSE: {test_mse:.8f}")
    print(f"Chart: {output_path}")

    if tune_hyperparams and result.get("best_params"):
        print("\nBest Hyperparameters:")
        for param, value in result["best_params"].items():
            print(f"  {param}: {value}")

    print()
    print("Next steps:")
    print("  1. Review the chart at outputs/optimized_training_results.html")
    print(
        "  2. If test_mse > 0.001, enable hyperparameter tuning (set tune_hyperparams=True)"
    )
    print("  3. Experiment with max_window (45 for <10% loss, 50 for more stability)")
    print("=" * 80)

    # Return results for dashboard integration
    return {
        "fig": fig,
        "test_mse": test_mse,
        "test_rmse": test_rmse,
        "cv_mse": cv_mse,
        "model": model,
        "scaler": result.get("scaler"),
        "pca": result.get("pca"),
        "train_rows": train_rows,
        "test_rows": test_rows,
        "best_params": result.get("best_params"),
        "output_path": str(output_path),
    }


def main():
    """Command-line interface for training script."""
    parser = argparse.ArgumentParser(
        description="Run optimized training with optional hyperparameter tuning"
    )
    parser.add_argument(
        "--symbol", type=str, default="AAPL", help="Stock symbol (default: AAPL)"
    )
    parser.add_argument(
        "--max-window",
        type=int,
        default=45,
        help="Warm-up window size (default: 45)",
    )
    parser.add_argument(
        "--tune",
        action="store_true",
        help="Enable Optuna hyperparameter tuning (50 trials)",
    )
    parser.add_argument(
        "--trials", type=int, default=50, help="Number of Optuna trials (default: 50)"
    )
    parser.add_argument(
        "--period", type=str, default="3mo", help="yfinance period (default: 3mo)"
    )
    parser.add_argument(
        "--interval", type=str, default="1h", help="yfinance interval (default: 1h)"
    )
    parser.add_argument(
        "--pca", action="store_true", help="Enable PCA dimensionality reduction"
    )
    parser.add_argument(
        "--gpu", action="store_true", help="Enable GPU acceleration (if CUDA available)"
    )

    args = parser.parse_args()

    # Run training with parsed arguments
    try:
        results = run_optimized_training(
            symbol=args.symbol,
            max_window=args.max_window,
            tune_hyperparams=args.tune,
            n_trials=args.trials,
            period=args.period,
            interval=args.interval,
            use_pca=args.pca,
            use_gpu=args.gpu,
        )

        print("\n✅ Training complete!")
        print(f"Output: {results['output_path']}")
        print(f"Test MSE: {results['test_mse']:.8f}")

    except Exception as e:
        print(f"\n❌ Training failed: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
