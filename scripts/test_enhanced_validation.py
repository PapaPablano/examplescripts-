#!/usr/bin/env python3
"""
Test Enhanced Validation Techniques
Demonstrates the new validation methods implemented.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import logging

# Import our new validation modules
from main_production_system.core.purged_cv import PurgedTimeSeriesSplit, validate_purged_splits
from src.option_analysis.residual_diagnostics import ResidualAnalyzer
from src.option_analysis.benchmark_models import BenchmarkComparator, NaiveForecast, MovingAverageForecast
from src.option_analysis.validation_report import ValidationReportGenerator

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def create_sample_data(n_samples: int = 1000, seed: int = 42) -> pd.DataFrame:
    """Create sample time series data for testing."""
    np.random.seed(seed)
    
    # Generate dates
    start_date = datetime(2020, 1, 1)
    dates = [start_date + timedelta(days=i) for i in range(n_samples)]
    
    # Generate synthetic price data with trend and seasonality
    t = np.arange(n_samples)
    trend = 0.01 * t
    seasonal = 5 * np.sin(2 * np.pi * t / 50)
    noise = np.random.normal(0, 2, n_samples)
    prices = 100 + trend + seasonal + noise
    
    # Create features
    returns = np.diff(prices, prepend=prices[0])
    ma_5 = pd.Series(prices).rolling(5).mean()
    ma_20 = pd.Series(prices).rolling(20).mean()
    
    # Create DataFrame
    df = pd.DataFrame({
        'timestamp': dates,
        'close': prices,
        'returns': returns,
        'ma_5': ma_5,
        'ma_20': ma_20,
        'target': prices  # For simplicity, predict price
    })
    
    # Add some engineered features
    df['close_lag_1'] = df['close'].shift(1)
    df['close_lag_2'] = df['close'].shift(2)
    df['returns_lag_1'] = df['returns'].shift(1)
    df['ma_ratio'] = df['ma_5'] / df['ma_20']
    
    return df.dropna()


def test_purged_cv():
    """Test Purged K-Fold Cross-Validation."""
    print("\n" + "="*60)
    print("TESTING PURGED K-FOLD CROSS-VALIDATION")
    print("="*60)
    
    # Create sample data
    df = create_sample_data(500)
    X = df[['close_lag_1', 'close_lag_2', 'returns_lag_1', 'ma_ratio']].values
    y = df['target'].values
    
    # Test PurgedTimeSeriesSplit
    purged_cv = PurgedTimeSeriesSplit(n_splits=3, embargo_pct=0.05, test_size=0.2)
    
    print(f"Data shape: {X.shape}")
    print(f"Purged CV splits: {purged_cv.get_n_splits()}")
    
    # Test splits
    for i, (train_idx, test_idx) in enumerate(purged_cv.split(X, y)):
        print(f"\nSplit {i+1}:")
        print(f"  Train size: {len(train_idx)}")
        print(f"  Test size: {len(test_idx)}")
        print(f"  Train range: {train_idx[0]}-{train_idx[-1]}")
        print(f"  Test range: {test_idx[0]}-{test_idx[-1]}")
        
        # Check for temporal leakage
        if len(train_idx) > 0 and len(test_idx) > 0:
            max_train_idx = np.max(train_idx)
            min_test_idx = np.min(test_idx)
            gap = min_test_idx - max_train_idx
            print(f"  Gap between train/test: {gap} samples")
    
    # Validate purged splits
    validation_passed, results = validate_purged_splits(X, y, purged_cv)
    print(f"\nValidation passed: {validation_passed}")
    print(f"Max correlation: {results['max_correlation']:.3f}")
    print(f"Average correlation: {results['avg_correlation']:.3f}")


def test_residual_diagnostics():
    """Test Residual Diagnostics."""
    print("\n" + "="*60)
    print("TESTING RESIDUAL DIAGNOSTICS")
    print("="*60)
    
    # Create sample residuals
    np.random.seed(42)
    n = 1000
    
    # Good residuals (white noise)
    good_residuals = np.random.normal(0, 1, n)
    
    # Bad residuals (autocorrelated)
    bad_residuals = np.zeros(n)
    for i in range(1, n):
        bad_residuals[i] = 0.5 * bad_residuals[i-1] + np.random.normal(0, 1)
    
    # Test analyzer
    analyzer = ResidualAnalyzer()
    
    # Analyze good residuals
    print("Analyzing GOOD residuals (white noise):")
    good_diagnostics = analyzer.analyze_residuals(good_residuals)
    print(f"  Diagnostics passed: {good_diagnostics.diagnostics_passed}")
    print(f"  Ljung-Box passed: {good_diagnostics.ljung_box_passed}")
    print(f"  Jarque-Bera passed: {good_diagnostics.jarque_bera_passed}")
    print(f"  ARCH test passed: {good_diagnostics.arch_passed}")
    print(f"  Issues: {good_diagnostics.issues}")
    print(f"  Warnings: {good_diagnostics.warnings}")
    
    # Analyze bad residuals
    print("\nAnalyzing BAD residuals (autocorrelated):")
    bad_diagnostics = analyzer.analyze_residuals(bad_residuals)
    print(f"  Diagnostics passed: {bad_diagnostics.diagnostics_passed}")
    print(f"  Ljung-Box passed: {bad_diagnostics.ljung_box_passed}")
    print(f"  Jarque-Bera passed: {bad_diagnostics.jarque_bera_passed}")
    print(f"  ARCH test passed: {bad_diagnostics.arch_passed}")
    print(f"  Issues: {bad_diagnostics.issues}")
    print(f"  Warnings: {bad_diagnostics.warnings}")
    
    # Generate reports
    print("\nGenerating diagnostic reports:")
    good_report = analyzer.generate_report(good_diagnostics)
    print("Good residuals report:")
    print(good_report[:500] + "..." if len(good_report) > 500 else good_report)


def test_benchmark_comparison():
    """Test Benchmark Model Comparison."""
    print("\n" + "="*60)
    print("TESTING BENCHMARK MODEL COMPARISON")
    print("="*60)
    
    # Create sample data
    df = create_sample_data(800)
    
    # Split data
    split_idx = int(0.8 * len(df))
    train_df = df[:split_idx]
    test_df = df[split_idx:]
    
    X_train = train_df[['close_lag_1', 'close_lag_2', 'returns_lag_1', 'ma_ratio']].values
    y_train = train_df['target'].values
    X_test = test_df[['close_lag_1', 'close_lag_2', 'returns_lag_1', 'ma_ratio']].values
    y_test = test_df['target'].values
    
    # Create a simple "our model" (linear regression)
    from sklearn.linear_model import LinearRegression
    our_model = LinearRegression()
    our_model.fit(X_train, y_train)
    our_predictions = our_model.predict(X_test)
    
    # Test benchmark comparison
    comparator = BenchmarkComparator()
    comparator.add_default_benchmarks()
    
    results = comparator.compare_models(
        X_train, y_train, X_test, y_test,
        target_model_name="Our Linear Model",
        target_predictions=our_predictions
    )
    
    # Generate comparison report
    report = comparator.generate_comparison_report(results)
    print("Benchmark Comparison Report:")
    print(report)


def test_validation_report():
    """Test Comprehensive Validation Report."""
    print("\n" + "="*60)
    print("TESTING VALIDATION REPORT GENERATION")
    print("="*60)
    
    # Create sample pipeline results
    sample_results = {
        'metrics': {
            'mae': 2.5,
            'rmse': 3.2,
            'r2': 0.75,
            'mape': 1.2,
            'directional_accuracy': 65.0
        },
        'leakage_report': {
            'passed': True,
            'issues': [],
            'warnings': []
        },
        'validation_results': {
            'residual_diagnostics': {
                'diagnostics_passed': True,
                'ljung_box_passed': True,
                'jarque_bera_passed': True,
                'arch_passed': True,
                'issues': [],
                'warnings': []
            },
            'benchmark_comparison': {
                'our_model_rank': 1,
                'improvement_over_best_benchmark': 15.2
            },
            'stability_metrics': {
                'is_stable': True,
                'is_overfitted': False,
                'mae_ratio': 1.1
            }
        },
        'split_warnings': []
    }
    
    # Generate comprehensive report
    generator = ValidationReportGenerator()
    report = generator.generate_report(sample_results, "Enhanced Validation Test Model")
    
    # Print text report
    text_report = generator.generate_text_report(report)
    print("Comprehensive Validation Report:")
    print(text_report)
    
    # Save reports
    generator.save_report(report, "enhanced_validation_report.json", "json")
    generator.save_report(report, "enhanced_validation_report.txt", "txt")
    print("\nReports saved to:")
    print("  - enhanced_validation_report.json")
    print("  - enhanced_validation_report.txt")


def main():
    """Run all validation tests."""
    print("ENHANCED TIME SERIES VALIDATION TESTING")
    print("="*60)
    print("Testing the three high-priority validation enhancements:")
    print("1. Purged K-Fold Cross-Validation")
    print("2. Residual Diagnostics")
    print("3. Benchmark Model Comparison")
    print("4. Comprehensive Validation Reports")
    
    try:
        # Test 1: Purged CV
        test_purged_cv()
        
        # Test 2: Residual Diagnostics
        test_residual_diagnostics()
        
        # Test 3: Benchmark Comparison
        test_benchmark_comparison()
        
        # Test 4: Validation Report
        test_validation_report()
        
        print("\n" + "="*60)
        print("ALL VALIDATION TESTS COMPLETED SUCCESSFULLY!")
        print("="*60)
        print("\nKey Benefits of Enhanced Validation:")
        print("✅ Prevents temporal leakage with Purged CV")
        print("✅ Ensures model quality with residual diagnostics")
        print("✅ Validates model value with benchmark comparison")
        print("✅ Provides actionable reports for deployment decisions")
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

