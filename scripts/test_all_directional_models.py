#!/usr/bin/env python3
"""
Test All Directional Models Script

This script runs walk-forward validation on all trained directional models
and compares their performance across different tickers.
"""

import pandas as pd
import numpy as np
import logging
import joblib
from pathlib import Path
import sys
from typing import Dict, Any, List
from sklearn.metrics import mean_absolute_error

# Add the main production system to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'main_production_system'))

from core.walk_forward_validation import WalkForwardValidator
from test_regime_specific_validation import load_walk_forward_data, create_engineered_features

def directional_accuracy_scorer(y_true, y_pred):
    """Scorer for directional accuracy (higher is better)."""
    y_pred = np.asarray(y_pred)
    y_true = np.asarray(y_true)

    if len(y_pred) < 2 or len(y_true) < 2:
        return 0.0

    pred_direction = np.sign(np.diff(y_pred))
    true_direction = np.sign(np.diff(y_true))

    correct = np.sum(pred_direction == true_direction)
    total = len(pred_direction)

    return (correct / total) * 100 if total > 0 else 0.0

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_directional_model(ticker: str) -> Any:
    """Load the appropriate directional model for a ticker."""
    # Try different model naming conventions
    model_paths = [
        f"models/xgboost_directional_{ticker}.pkl",
        f"models/xgboost_simple_{ticker}.pkl"
    ]
    
    for model_path in model_paths:
        if Path(model_path).exists():
            try:
                model = joblib.load(model_path)
                logger.info(f"✓ Loaded model for {ticker}: {model_path}")
                return model
            except Exception as e:
                logger.warning(f"Failed to load {model_path}: {e}")
                continue
    
    logger.warning(f"No model found for {ticker}")
    return None


def simple_walk_forward_validation(data: pd.DataFrame, model, features: list, target_col: str, 
                                 initial_train_size: int = 50, test_size: int = 5, step_size: int = 3) -> pd.DataFrame:
    """
    Simple walk-forward validation implementation for XGBoost models.
    """
    results = []
    
    # Prepare features and target
    X = data[features].fillna(0)  # Simple NaN handling
    y = data[target_col]
    
    # Walk-forward validation
    for i in range(initial_train_size, len(data) - test_size + 1, step_size):
        # Training data
        train_start = max(0, i - initial_train_size)
        train_end = i
        X_train = X.iloc[train_start:train_end]
        y_train = y.iloc[train_start:train_end]
        
        # Test data
        test_start = i
        test_end = min(len(data), i + test_size)
        X_test = X.iloc[test_start:test_end]
        y_test = y.iloc[test_start:test_end]
        
        if len(X_train) < 10 or len(X_test) < 1:  # Skip if insufficient data
            continue
            
        try:
            # Train model on training data
            model.fit(X_train, y_train)
            
            # Make predictions
            y_pred = model.predict(X_test)
            
            # Calculate metrics
            mae = mean_absolute_error(y_test, y_pred)
            directional_acc = directional_accuracy_scorer(y_test, y_pred)
            
            # Determine volatility regime (simplified)
            price_volatility = data['close'].iloc[train_start:train_end].pct_change().std() * np.sqrt(252)
            if price_volatility < 0.2:
                regime = 'LOW'
            elif price_volatility < 0.4:
                regime = 'MEDIUM'
            else:
                regime = 'HIGH'
            
            results.append({
                'window': len(results) + 1,
                'train_start': train_start,
                'train_end': train_end,
                'test_start': test_start,
                'test_end': test_end,
                'mae': mae,
                'directional_accuracy': directional_acc,
                'volatility_regime': regime,
                'test_size': len(X_test)
            })
            
        except Exception as e:
            logger.warning(f"Error in window {len(results) + 1}: {e}")
            continue
    
    return pd.DataFrame(results)

def run_walk_forward_validation(
    ticker: str,
    model: Any,
    data_path: str = 'walk-foward-csv',
    initial_train_size: int = 50,
    test_size: int = 5,
    step_size: int = 3,
    window_type: str = 'expanding'
) -> pd.DataFrame:
    """Run walk-forward validation for a given ticker and model."""
    logger.info(f"\n{'='*80}")
    logger.info(f"TESTING DIRECTIONAL MODEL: {ticker}")
    logger.info(f"{'='*80}")

    # Load and prepare data
    ticker_data_file = next(Path(data_path).glob(f"{ticker}*.csv"), None)
    if not ticker_data_file:
        logger.error(f"Data file for {ticker} not found in {data_path}")
        return pd.DataFrame()
    
    df = load_walk_forward_data(ticker)
    df_engineered = create_engineered_features(df.copy())

    if df_engineered.empty:
        logger.warning(f"No engineered data for {ticker}. Skipping validation.")
        return pd.DataFrame()

    # Ensure target column exists
    if 'target' not in df_engineered.columns:
        logger.error(f"'target' column not found in engineered data for {ticker}. Cannot run validation.")
        return pd.DataFrame()

    # Prepare features (exclude target, regime, and timestamp columns)
    features = [col for col in df_engineered.columns if col not in ['target', 'regime', 'timestamp']]
    
    # Run simple walk-forward validation
    results_df = simple_walk_forward_validation(
        data=df_engineered,
        model=model,
        features=features,
        target_col='target',
        initial_train_size=initial_train_size,
        test_size=test_size,
        step_size=step_size
    )
    
    if not results_df.empty:
        logger.info(f"✓ Directional model validation completed for {ticker}")
        logger.info(f"  Total Windows: {len(results_df)}")
        logger.info(f"  Mean Directional Accuracy: {results_df['directional_accuracy'].mean():.1f}%")
        logger.info(f"  Mean MAE: {results_df['mae'].mean():.3f}")
        logger.info(f"  Regime Distribution: {results_df['volatility_regime'].value_counts().to_dict()}")
    else:
        logger.warning(f"No validation results for {ticker}")
    
    return results_df


def main():
    """Main function to test all directional models."""
    logger.info("Starting Comprehensive Directional Model Testing")
    logger.info("=" * 80)
    
    # Define tickers to test
    tickers = ["NASDAQ_CRWD", "NASDAQ_CLSK", "NASDAQ_SOFI", "NYSE_DIS", "NYSE_TSM", "NYSE_SMR"]
    
    all_results = []
    successful_tests = []
    failed_tests = []
    
    for ticker in tickers:
        # Load model
        model = load_directional_model(ticker)
        
        if model is None:
            logger.warning(f"No model available for {ticker}. Skipping.")
            failed_tests.append(ticker)
            continue
        
        try:
            # Run walk-forward validation
            results_df = run_walk_forward_validation(ticker, model)
            
            if not results_df.empty:
                results_df['ticker'] = ticker
                results_df['model_type'] = 'directional'
                all_results.append(results_df)
                successful_tests.append(ticker)
                logger.info(f"✓ Successfully tested {ticker}")
            else:
                logger.warning(f"No results generated for {ticker}")
                failed_tests.append(ticker)
                
        except Exception as e:
            logger.error(f"❌ Error testing {ticker}: {e}")
            failed_tests.append(ticker)
    
    # Combine all results
    if all_results:
        final_results_df = pd.concat(all_results, ignore_index=True)
        
        # Save comprehensive results
        results_path = Path('validation_results/directional_models_comparison.csv')
        results_path.parent.mkdir(parents=True, exist_ok=True)
        final_results_df.to_csv(results_path, index=False)
        logger.info(f"✓ Results saved to: {results_path}")
        
        # Generate summary report
        logger.info(f"\n{'='*80}")
        logger.info("DIRECTIONAL MODELS COMPARISON RESULTS")
        logger.info(f"{'='*80}")
        
        # Overall performance by ticker
        ticker_performance = final_results_df.groupby('ticker').agg(
            mean_directional_accuracy=('directional_accuracy', 'mean'),
            std_directional_accuracy=('directional_accuracy', 'std'),
            mean_mae=('mae', 'mean'),
            std_mae=('mae', 'std'),
            total_windows=('directional_accuracy', 'count')
        ).round(2)
        
        logger.info("\nPerformance by Ticker:")
        logger.info(ticker_performance.to_string())
        
        # Overall statistics
        overall_accuracy = final_results_df['directional_accuracy'].mean()
        overall_mae = final_results_df['mae'].mean()
        total_windows = len(final_results_df)
        
        logger.info(f"\nOverall Performance:")
        logger.info(f"  Total Windows: {total_windows}")
        logger.info(f"  Average Directional Accuracy: {overall_accuracy:.1f}%")
        logger.info(f"  Average MAE: {overall_mae:.3f}")
        
        # Best and worst performers
        best_accuracy_ticker = ticker_performance['mean_directional_accuracy'].idxmax()
        best_accuracy_score = ticker_performance['mean_directional_accuracy'].max()
        worst_accuracy_ticker = ticker_performance['mean_directional_accuracy'].idxmin()
        worst_accuracy_score = ticker_performance['mean_directional_accuracy'].min()
        
        best_mae_ticker = ticker_performance['mean_mae'].idxmin()
        best_mae_score = ticker_performance['mean_mae'].min()
        worst_mae_ticker = ticker_performance['mean_mae'].idxmax()
        worst_mae_score = ticker_performance['mean_mae'].max()
        
        logger.info(f"\nBest Performers:")
        logger.info(f"  Highest Directional Accuracy: {best_accuracy_ticker} ({best_accuracy_score:.1f}%)")
        logger.info(f"  Lowest MAE: {best_mae_ticker} ({best_mae_score:.3f})")
        
        logger.info(f"\nWorst Performers:")
        logger.info(f"  Lowest Directional Accuracy: {worst_accuracy_ticker} ({worst_accuracy_score:.1f}%)")
        logger.info(f"  Highest MAE: {worst_mae_ticker} ({worst_mae_score:.3f})")
        
        # Regime-specific performance
        logger.info(f"\nRegime-Specific Performance:")
        regime_perf = final_results_df.groupby('volatility_regime').agg(
            accuracy=('directional_accuracy', 'mean'),
            mae=('mae', 'mean'),
            windows=('volatility_regime', 'count')
        ).round(1)
        
        for regime, row in regime_perf.iterrows():
            logger.info(f"  {regime} Regime: {row['accuracy']:.1f}% accuracy, {row['mae']:.3f} MAE, {int(row['windows'])} windows")
        
        # Save summary to file
        summary_path = Path('validation_results/directional_models_summary.txt')
        with open(summary_path, 'w') as f:
            f.write("DIRECTIONAL MODELS COMPARISON SUMMARY\n")
            f.write("=" * 50 + "\n\n")
            f.write("Performance by Ticker:\n")
            f.write(ticker_performance.to_string())
            f.write(f"\n\nOverall Performance:\n")
            f.write(f"  Total Windows: {total_windows}\n")
            f.write(f"  Average Directional Accuracy: {overall_accuracy:.1f}%\n")
            f.write(f"  Average MAE: {overall_mae:.3f}\n")
            f.write(f"\nBest Performers:\n")
            f.write(f"  Highest Directional Accuracy: {best_accuracy_ticker} ({best_accuracy_score:.1f}%)\n")
            f.write(f"  Lowest MAE: {best_mae_ticker} ({best_mae_score:.3f})\n")
            f.write(f"\nWorst Performers:\n")
            f.write(f"  Lowest Directional Accuracy: {worst_accuracy_ticker} ({worst_accuracy_score:.1f}%)\n")
            f.write(f"  Highest MAE: {worst_mae_ticker} ({worst_mae_score:.3f})\n")
            f.write(f"\nRegime-Specific Performance:\n")
            for regime, row in regime_perf.iterrows():
                f.write(f"  {regime} Regime: {row['accuracy']:.1f}% accuracy, {row['mae']:.3f} MAE, {int(row['windows'])} windows\n")
        
        logger.info(f"✓ Summary report saved to: {summary_path}")
        
    else:
        logger.warning("No validation results generated. Check model loading and data availability.")
    
    # Final summary
    logger.info(f"\n{'='*80}")
    logger.info("TESTING SUMMARY")
    logger.info(f"{'='*80}")
    logger.info(f"Successful tests: {len(successful_tests)}")
    for ticker in successful_tests:
        logger.info(f"  ✓ {ticker}")
    
    if failed_tests:
        logger.info(f"Failed tests: {len(failed_tests)}")
        for ticker in failed_tests:
            logger.info(f"  ❌ {ticker}")
    
    logger.info(f"\n{'='*80}")
    logger.info("DIRECTIONAL MODEL TESTING COMPLETE")
    logger.info(f"{'='*80}")


if __name__ == "__main__":
    main()
