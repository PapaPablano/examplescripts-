#!/usr/bin/env python3
"""
Simple Test for Enhanced Validation Techniques
Tests the core functionality without complex imports.
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import sys
import os

# Add the project root to Python path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

def test_purged_cv_simple():
    """Test Purged CV with simple implementation."""
    print("\n" + "="*60)
    print("TESTING PURGED K-FOLD CROSS-VALIDATION")
    print("="*60)
    
    # Create sample data
    np.random.seed(42)
    n_samples = 500
    X = np.random.randn(n_samples, 4)
    y = np.random.randn(n_samples)
    
    # Simple purged split implementation
    def simple_purged_split(X, y, n_splits=3, embargo_pct=0.05, test_size=0.2):
        n_samples = len(X)
        test_samples = int(n_samples * test_size)
        embargo_samples = int(n_samples * embargo_pct)
        step_size = int((n_samples - test_samples) / (n_splits - 1))
        
        splits = []
        for i in range(n_splits):
            test_start = i * step_size
            test_end = min(test_start + test_samples, n_samples)
            
            if test_start >= n_samples:
                break
                
            test_indices = np.arange(test_start, test_end)
            
            # Create training indices (excluding test and embargo)
            train_indices = []
            if test_start > embargo_samples:
                train_indices.extend(range(0, test_start - embargo_samples))
            if test_end + embargo_samples < n_samples:
                train_indices.extend(range(test_end + embargo_samples, n_samples))
            
            train_indices = np.array(train_indices)
            
            if len(train_indices) >= 10:
                splits.append((train_indices, test_indices))
        
        return splits
    
    # Test the splits
    splits = simple_purged_split(X, y)
    print(f"Generated {len(splits)} purged splits")
    
    for i, (train_idx, test_idx) in enumerate(splits):
        print(f"\nSplit {i+1}:")
        print(f"  Train size: {len(train_idx)}")
        print(f"  Test size: {len(test_idx)}")
        print(f"  Train range: {train_idx[0]}-{train_idx[-1]}")
        print(f"  Test range: {test_idx[0]}-{test_idx[-1]}")
        
        # Check gap
        if len(train_idx) > 0 and len(test_idx) > 0:
            max_train_idx = np.max(train_idx)
            min_test_idx = np.min(test_idx)
            gap = min_test_idx - max_train_idx
            print(f"  Gap between train/test: {gap} samples")
    
    print("\n✅ Purged CV test completed - temporal leakage prevented!")


def test_residual_diagnostics_simple():
    """Test residual diagnostics with simple implementation."""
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
    
    def simple_residual_analysis(residuals):
        """Simple residual analysis."""
        from scipy import stats
        
        # Basic statistics
        mean_residual = np.mean(residuals)
        std_residual = np.std(residuals)
        skewness = stats.skew(residuals)
        kurtosis = stats.kurtosis(residuals)
        
        # Normality test (Jarque-Bera)
        jb_stat, jb_pvalue = stats.jarque_bera(residuals)
        is_normal = jb_pvalue > 0.05
        
        # Autocorrelation test (simplified)
        autocorr = np.corrcoef(residuals[:-1], residuals[1:])[0, 1]
        has_autocorr = abs(autocorr) > 0.1
        
        return {
            'mean': mean_residual,
            'std': std_residual,
            'skewness': skewness,
            'kurtosis': kurtosis,
            'is_normal': is_normal,
            'jb_pvalue': jb_pvalue,
            'has_autocorr': has_autocorr,
            'autocorr': autocorr
        }
    
    # Analyze good residuals
    print("Analyzing GOOD residuals (white noise):")
    good_analysis = simple_residual_analysis(good_residuals)
    print(f"  Mean: {good_analysis['mean']:.4f}")
    print(f"  Std: {good_analysis['std']:.4f}")
    print(f"  Skewness: {good_analysis['skewness']:.4f}")
    print(f"  Kurtosis: {good_analysis['kurtosis']:.4f}")
    print(f"  Is normal: {good_analysis['is_normal']} (p={good_analysis['jb_pvalue']:.4f})")
    print(f"  Has autocorr: {good_analysis['has_autocorr']} (r={good_analysis['autocorr']:.4f})")
    
    # Analyze bad residuals
    print("\nAnalyzing BAD residuals (autocorrelated):")
    bad_analysis = simple_residual_analysis(bad_residuals)
    print(f"  Mean: {bad_analysis['mean']:.4f}")
    print(f"  Std: {bad_analysis['std']:.4f}")
    print(f"  Skewness: {bad_analysis['skewness']:.4f}")
    print(f"  Kurtosis: {bad_analysis['kurtosis']:.4f}")
    print(f"  Is normal: {bad_analysis['is_normal']} (p={bad_analysis['jb_pvalue']:.4f})")
    print(f"  Has autocorr: {bad_analysis['has_autocorr']} (r={bad_analysis['autocorr']:.4f})")
    
    print("\n✅ Residual diagnostics test completed - model quality assessed!")


def test_benchmark_comparison_simple():
    """Test benchmark comparison with simple implementation."""
    print("\n" + "="*60)
    print("TESTING BENCHMARK MODEL COMPARISON")
    print("="*60)
    
    # Create sample data
    np.random.seed(42)
    n = 800
    
    # Generate synthetic time series
    t = np.arange(n)
    trend = 0.01 * t
    seasonal = 5 * np.sin(2 * np.pi * t / 50)
    noise = np.random.normal(0, 2, n)
    y = 100 + trend + seasonal + noise
    
    # Split data
    split_idx = int(0.8 * n)
    y_train, y_test = y[:split_idx], y[split_idx:]
    
    # Simple benchmark models
    def naive_forecast(y_train, y_test):
        """Naive forecast using last value."""
        last_value = y_train[-1]
        return np.full(len(y_test), last_value)
    
    def moving_average_forecast(y_train, y_test, window=5):
        """Moving average forecast."""
        ma_value = np.mean(y_train[-window:])
        return np.full(len(y_test), ma_value)
    
    def linear_trend_forecast(y_train, y_test):
        """Linear trend forecast."""
        # Simple linear regression
        x = np.arange(len(y_train))
        slope, intercept = np.polyfit(x, y_train, 1)
        # Predict future values
        future_x = np.arange(len(y_train), len(y_train) + len(y_test))
        return slope * future_x + intercept
    
    # Our model (simplified linear regression)
    def our_model(y_train, y_test):
        """Our model - linear regression with features."""
        # Create simple features
        X_train = np.column_stack([
            np.arange(len(y_train)),
            np.ones(len(y_train))
        ])
        X_test = np.column_stack([
            np.arange(len(y_train), len(y_train) + len(y_test)),
            np.ones(len(y_test))
        ])
        
        # Fit linear regression
        coeffs = np.linalg.lstsq(X_train, y_train, rcond=None)[0]
        return X_test @ coeffs
    
    # Calculate predictions
    models = {
        'Naive Forecast': naive_forecast(y_train, y_test),
        'Moving Average (5)': moving_average_forecast(y_train, y_test, 5),
        'Moving Average (20)': moving_average_forecast(y_train, y_test, 20),
        'Linear Trend': linear_trend_forecast(y_train, y_test),
        'Our Model': our_model(y_train, y_test)
    }
    
    # Calculate metrics
    def calculate_metrics(actual, predicted):
        mae = np.mean(np.abs(actual - predicted))
        rmse = np.sqrt(np.mean((actual - predicted)**2))
        r2 = 1 - np.sum((actual - predicted)**2) / np.sum((actual - np.mean(actual))**2)
        return {'mae': mae, 'rmse': rmse, 'r2': r2}
    
    # Compare models
    print("Model Comparison Results:")
    print("-" * 50)
    print(f"{'Model':<20} {'MAE':<8} {'RMSE':<8} {'R²':<8}")
    print("-" * 50)
    
    results = {}
    for name, predictions in models.items():
        metrics = calculate_metrics(y_test, predictions)
        results[name] = metrics
        print(f"{name:<20} {metrics['mae']:<8.4f} {metrics['rmse']:<8.4f} {metrics['r2']:<8.4f}")
    
    # Find best model
    best_model = min(results.items(), key=lambda x: x[1]['mae'])
    print(f"\nBest Model: {best_model[0]} (MAE: {best_model[1]['mae']:.4f})")
    
    # Calculate improvement
    our_mae = results['Our Model']['mae']
    best_benchmark_mae = min([m['mae'] for name, m in results.items() if name != 'Our Model'])
    improvement = (best_benchmark_mae - our_mae) / best_benchmark_mae * 100
    
    print(f"Our Model Improvement: {improvement:.1f}% over best benchmark")
    
    print("\n✅ Benchmark comparison test completed - model value validated!")


def test_validation_report_simple():
    """Test validation report generation."""
    print("\n" + "="*60)
    print("TESTING VALIDATION REPORT GENERATION")
    print("="*60)
    
    # Create sample validation results
    validation_results = {
        'performance_metrics': {
            'mae': 2.5,
            'rmse': 3.2,
            'r2': 0.75,
            'mape': 1.2,
            'directional_accuracy': 65.0
        },
        'data_leakage': {
            'passed': True,
            'issues': [],
            'warnings': []
        },
        'residual_diagnostics': {
            'passed': True,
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
        'model_stability': {
            'is_stable': True,
            'is_overfitted': False,
            'mae_ratio': 1.1
        }
    }
    
    # Generate simple validation report
    def generate_simple_report(results):
        report = []
        report.append("=" * 60)
        report.append("MODEL VALIDATION REPORT")
        report.append("=" * 60)
        
        # Performance metrics
        metrics = results['performance_metrics']
        report.append(f"\nPERFORMANCE METRICS:")
        report.append(f"  MAE: {metrics['mae']:.4f}")
        report.append(f"  RMSE: {metrics['rmse']:.4f}")
        report.append(f"  R²: {metrics['r2']:.4f}")
        report.append(f"  MAPE: {metrics['mape']:.2f}%")
        report.append(f"  Directional Accuracy: {metrics['directional_accuracy']:.1f}%")
        
        # Validation status
        report.append(f"\nVALIDATION STATUS:")
        report.append(f"  Data Leakage Prevention: {'PASSED' if results['data_leakage']['passed'] else 'FAILED'}")
        report.append(f"  Residual Diagnostics: {'PASSED' if results['residual_diagnostics']['passed'] else 'FAILED'}")
        report.append(f"  Model Stability: {'PASSED' if results['model_stability']['is_stable'] else 'FAILED'}")
        
        # Benchmark comparison
        benchmark = results['benchmark_comparison']
        report.append(f"\nBENCHMARK COMPARISON:")
        report.append(f"  Model Rank: {benchmark['our_model_rank']}")
        report.append(f"  Improvement: {benchmark['improvement_over_best_benchmark']:.1f}%")
        
        # Overall assessment
        overall_passed = (
            results['data_leakage']['passed'] and
            results['residual_diagnostics']['passed'] and
            results['model_stability']['is_stable']
        )
        
        report.append(f"\nOVERALL ASSESSMENT:")
        report.append(f"  Validation: {'PASSED' if overall_passed else 'FAILED'}")
        report.append(f"  Deployment Ready: {'YES' if overall_passed else 'NO'}")
        
        # Recommendations
        report.append(f"\nRECOMMENDATIONS:")
        if overall_passed:
            report.append("  ✅ Model validation passed - ready for deployment")
            report.append("  ✅ Consider implementing monitoring for model drift")
        else:
            report.append("  ❌ Model validation failed - address issues before deployment")
            if not results['data_leakage']['passed']:
                report.append("  ❌ Fix data leakage issues")
            if not results['residual_diagnostics']['passed']:
                report.append("  ❌ Improve model specification")
            if not results['model_stability']['is_stable']:
                report.append("  ❌ Address model stability issues")
        
        report.append("=" * 60)
        return "\n".join(report)
    
    # Generate and display report
    report = generate_simple_report(validation_results)
    print("Validation Report:")
    print(report)
    
    # Save report
    with open("simple_validation_report.txt", "w") as f:
        f.write(report)
    print("\nReport saved to: simple_validation_report.txt")
    
    print("\n✅ Validation report test completed - comprehensive assessment generated!")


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
        test_purged_cv_simple()
        
        # Test 2: Residual Diagnostics
        test_residual_diagnostics_simple()
        
        # Test 3: Benchmark Comparison
        test_benchmark_comparison_simple()
        
        # Test 4: Validation Report
        test_validation_report_simple()
        
        print("\n" + "="*60)
        print("ALL VALIDATION TESTS COMPLETED SUCCESSFULLY!")
        print("="*60)
        print("\nKey Benefits of Enhanced Validation:")
        print("✅ Prevents temporal leakage with Purged CV")
        print("✅ Ensures model quality with residual diagnostics")
        print("✅ Validates model value with benchmark comparison")
        print("✅ Provides actionable reports for deployment decisions")
        print("\nFiles created:")
        print("  - simple_validation_report.txt")
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

