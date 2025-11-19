#!/usr/bin/env python3
"""
Example: Using XGBoost with the Hybrid Ensemble System

This script demonstrates:
1. Loading the tuned XGBoost model
2. Fitting ARIMA-GARCH + XGBoost ensemble
3. Optimizing ensemble weights
4. Making hybrid predictions
"""

import sys
from pathlib import Path
import numpy as np
import pandas as pd

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from hybrid_ensemble_system import HybridEnsembleSystem


def main():
    """Demonstrate ensemble with XGBoost integration."""
    
    print("\n" + "="*70)
    print("HYBRID ENSEMBLE WITH XGBOOST - EXAMPLE")
    print("="*70 + "\n")
    
    # Initialize ensemble
    ensemble = HybridEnsembleSystem()
    
    # Step 1: Load XGBoost model
    print("Step 1: Loading tuned XGBoost model...")
    print("-" * 70)
    xgb_available = ensemble.load_tuned_xgboost()
    
    if not xgb_available:
        print("\n⚠️  XGBoost model not available.")
        print("To train XGBoost, run:")
        print("  python xgboost_tuning.py <feature_engineered_data.csv>\n")
        print("The ensemble will still work with ARIMA-GARCH only.")
    else:
        print("\n✓ XGBoost model ready for ensemble predictions\n")
    
    # Step 2: Fit ensemble on real data
    print("\nStep 2: Fitting ensemble on CRWD data...")
    print("-" * 70)
    
    ticker = "CRWD"
    data_files = list(Path(".").glob(f"{ticker}*.csv"))
    
    if not data_files:
        print(f"⚠️  No data file found for {ticker}")
        print("Using synthetic data for demonstration...")
        
        # Create synthetic example data
        n_samples = 300
        prices = np.cumsum(np.random.randn(n_samples)) + 100
        df = pd.DataFrame({'close': prices})
        df.to_csv('synthetic_prices.csv', index=False)
        data_path = Path('synthetic_prices.csv')
    else:
        data_path = data_files[0]
        print(f"Using data file: {data_path}")
    
    result = ensemble.fit(ticker, data_path)
    
    if result:
        print("\n✓ Ensemble fitted successfully")
        print(f"  ARIMA Model: {result['arima_result']['model']}")
        print(f"  XGBoost Status: {result['xgb_status']}")
        print(f"  Ensemble Status: {result['ensemble_status']}")
        
        # Step 3: Generate synthetic forecasts for demonstration
        print("\n\nStep 3: Demonstrating weight optimization...")
        print("-" * 70)
        
        # Create synthetic ARIMA and XGBoost forecasts
        np.random.seed(42)
        horizon = 15
        actual_prices = 100 + np.cumsum(np.random.randn(horizon) * 0.5)
        
        # ARIMA forecast (good at trend following)
        arima_forecast = actual_prices + np.random.randn(horizon) * 0.3
        
        # XGBoost forecast (good at capturing reversals)
        xgb_forecast = actual_prices + np.random.randn(horizon) * 0.5
        
        print(f"Generated {horizon}-day forecast for demonstration")
        print(f"  ARIMA RMSE: {np.sqrt(np.mean((actual_prices - arima_forecast)**2)):.4f}")
        print(f"  XGBoost RMSE: {np.sqrt(np.mean((actual_prices - xgb_forecast)**2)):.4f}")
        
        # Optimize weights
        print("\nOptimizing ensemble weights...")
        optimal_weights = ensemble.optimize_weights(
            arima_forecast,
            xgb_forecast,
            actual_prices
        )
        
        # Step 4: Make ensemble prediction
        print("\n\nStep 4: Making ensemble predictions...")
        print("-" * 70)
        
        # Predict for first day
        prediction = ensemble.predict(arima_forecast[0], xgb_forecast[0])
        
        print(f"Day 1 Prediction:")
        print(f"  ARIMA:    {arima_forecast[0]:8.2f}")
        print(f"  XGBoost:  {xgb_forecast[0]:8.2f}")
        print(f"  Ensemble: {prediction['ensemble_forecast']:8.2f}")
        print(f"  Actual:   {actual_prices[0]:8.2f}")
        print(f"\nWeights Used:")
        print(f"  ARIMA:    {optimal_weights['arima']:.2%}")
        print(f"  XGBoost:  {optimal_weights['xgb']:.2%}")
        
        # Compute ensemble RMSE
        ensemble_forecasts = np.array([
            ensemble.predict(arima_forecast[i], xgb_forecast[i])['ensemble_forecast']
            for i in range(horizon)
        ])
        
        ensemble_rmse = np.sqrt(np.mean((actual_prices - ensemble_forecasts)**2))
        arima_rmse = np.sqrt(np.mean((actual_prices - arima_forecast)**2))
        xgb_rmse = np.sqrt(np.mean((actual_prices - xgb_forecast)**2))
        
        print(f"\n\nForecast Horizon Performance:")
        print(f"  ARIMA RMSE:    {arima_rmse:.4f}")
        print(f"  XGBoost RMSE:  {xgb_rmse:.4f}")
        print(f"  Ensemble RMSE: {ensemble_rmse:.4f} (best: {min(arima_rmse, xgb_rmse):.4f})")
        
        if ensemble_rmse < min(arima_rmse, xgb_rmse):
            improvement = ((min(arima_rmse, xgb_rmse) - ensemble_rmse) / min(arima_rmse, xgb_rmse)) * 100
            print(f"\n✓ Ensemble improved over best component by {improvement:.1f}%")
        else:
            print(f"\n✓ Ensemble provides diversified predictions")
    
    print("\n" + "="*70)
    print("✅ ENSEMBLE DEMONSTRATION COMPLETE")
    print("="*70 + "\n")
    
    print("Next Steps:")
    print("1. Train XGBoost: python xgboost_tuning.py <feature_data.csv>")
    print("2. Use in production: from hybrid_ensemble_system import HybridEnsembleSystem")
    print("3. Integrate with dashboard: See dashboard_app.py")
    print()


if __name__ == "__main__":
    main()
