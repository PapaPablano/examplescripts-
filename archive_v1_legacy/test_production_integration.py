#!/usr/bin/env python3
"""
Integration test: Production classifier + ensemble + monitoring
Tests the complete production pipeline end-to-end
"""

import sys
import pandas as pd
import numpy as np
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / 'src'))

from production_stock_classifier import ProductionStockClassifier
from hybrid_ensemble_system import HybridEnsembleSystem
from automated_model_monitoring import AutomatedModelMonitoring


def test_classifier_only():
    """Test stock classifier on available data"""
    print("\n" + "="*70)
    print("TEST 1: Stock Classifier on CRWD & CLSK")
    print("="*70)
    
    classifier = ProductionStockClassifier()
    
    # Test CRWD (stable stock)
    print("\n📊 Classifying CRWD (stable)...")
    try:
        result_crwd = classifier.classify_and_forecast('CRWD', '.')
        print(f"  ✓ Classification: {result_crwd['classification']}")
        print(f"  ✓ ARCH-LM: {result_crwd.get('arch_lm_statistic', 'N/A'):.2f}")
        print(f"  ✓ Model: {result_crwd['model']}")
        rmse = result_crwd.get('metrics', {}).get('rmse', 'N/A') if isinstance(result_crwd.get('metrics'), dict) else result_crwd.get('rmse', 'N/A')
        if isinstance(rmse, (int, float)):
            print(f"  ✓ RMSE: {rmse:.4f}")
        else:
            print(f"  ✓ RMSE: {rmse}")
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return False
    
    # Test CLSK (volatile stock)
    print("\n📊 Classifying CLSK (volatile)...")
    try:
        result_clsk = classifier.classify_and_forecast('CLSK', '.')
        print(f"  ✓ Classification: {result_clsk['classification']}")
        print(f"  ✓ ARCH-LM: {result_clsk.get('arch_lm_statistic', 'N/A'):.2f}")
        print(f"  ✓ Model: {result_clsk['model']}")
        rmse = result_clsk.get('metrics', {}).get('rmse', 'N/A') if isinstance(result_clsk.get('metrics'), dict) else result_clsk.get('rmse', 'N/A')
        if isinstance(rmse, (int, float)):
            print(f"  ✓ RMSE: {rmse:.4f}")
        else:
            print(f"  ✓ RMSE: {rmse}")
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return False
    
    # Verify correct classifications (CRWD stable, CLSK volatile)
    if result_crwd['classification'] == 'STABLE' and result_clsk['classification'] == 'HIGH_VOLATILITY':
        print("\n✅ Classification test PASSED: Correct ARCH discrimination")
        return True
    else:
        print(f"\n❌ Classification test FAILED")
        print(f"   CRWD: {result_crwd['classification']} (expected STABLE)")
        print(f"   CLSK: {result_clsk['classification']} (expected HIGH_VOLATILITY)")
        return False


def test_ensemble_framework():
    """Test ensemble system (with synthetic data)"""
    print("\n" + "="*70)
    print("TEST 2: Hybrid Ensemble System")
    print("="*70)
    
    try:
        ensemble = HybridEnsembleSystem()
        
        # Synthetic example
        np.random.seed(42)
        n_samples = 100
        
        # Create synthetic forecasts
        actual = np.random.normal(100, 5, n_samples)
        arima_pred = actual + np.random.normal(0, 2, n_samples)
        xgb_pred = actual + np.random.normal(0, 3, n_samples)
        
        print("\n📊 Generated synthetic data:")
        print(f"  • {n_samples} forecast samples")
        print(f"  • ARIMA RMSE: {np.sqrt(np.mean((actual - arima_pred)**2)):.4f}")
        print(f"  • XGBoost RMSE: {np.sqrt(np.mean((actual - xgb_pred)**2)):.4f}")
        
        # Test weight optimization
        print("\n🔧 Optimizing ensemble weights...")
        optimal_weights = ensemble.optimize_weights(arima_pred, xgb_pred, actual)
        print(f"  ✓ ARIMA weight: {optimal_weights['arima']:.3f}")
        print(f"  ✓ XGBoost weight: {optimal_weights['xgb']:.3f}")
        
        # Test prediction
        ensemble_result = ensemble.predict(arima_pred[0], xgb_pred[0])
        print(f"\n📈 Ensemble prediction:")
        print(f"  • ARIMA forecast: {arima_pred[0]:.2f}")
        print(f"  • XGBoost forecast: {xgb_pred[0]:.2f}")
        print(f"  • Ensemble forecast: {ensemble_result['ensemble_forecast']:.2f}")
        
        print("\n✅ Ensemble test PASSED")
        return True
        
    except Exception as e:
        print(f"\n❌ Ensemble test FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_monitoring():
    """Test monitoring system (with synthetic data)"""
    print("\n" + "="*70)
    print("TEST 3: Automated Model Monitoring")
    print("="*70)
    
    try:
        monitoring = AutomatedModelMonitoring()
        
        # Create synthetic monitoring data matching classifier output format
        print("\n📊 Creating synthetic monitoring data...")
        results = []
        for i in range(5):
            results.append({
                'ticker': 'TEST' + str(i),
                'classification': np.random.choice(['STABLE', 'HIGH_VOLATILITY']),
                'arch_lm_statistic': np.random.uniform(1, 100),
                'model': 'ARIMA(1,1,1)' if i % 2 == 0 else 'ARIMA(1,1,1)-GARCH(1,1)',
                'metrics': {
                    'me': np.random.uniform(-1, 1),
                    'rmse': np.random.uniform(1, 10),
                    'mae': np.random.uniform(1, 10),
                    'mpe': np.random.uniform(0, 30)
                }
            })
        
        results_df = pd.DataFrame(results)
        
        # Generate report
        print("📝 Generating daily report...")
        report = monitoring.generate_daily_report(results_df)
        
        # Check report content
        if 'CLASSIFICATION' in report and 'PERFORMANCE' in report:
            print("  ✓ Report generated successfully")
            print(f"  ✓ Report length: {len(report)} characters")
            print("\n📄 Report preview (first 500 chars):")
            print("  " + report[:500].replace("\n", "\n  "))
        else:
            print("  ✗ Report generation failed")
            return False
        
        print("\n✅ Monitoring test PASSED")
        return True
        
    except Exception as e:
        print(f"\n❌ Monitoring test FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all integration tests"""
    print("\n" + "🚀 "*20)
    print("PRODUCTION INTEGRATION TEST SUITE")
    print("🚀 "*20)
    
    results = []
    
    # Test 1: Classifier
    results.append(("Stock Classifier", test_classifier_only()))
    
    # Test 2: Ensemble
    results.append(("Ensemble System", test_ensemble_framework()))
    
    # Test 3: Monitoring
    results.append(("Monitoring System", test_monitoring()))
    
    # Summary
    print("\n" + "="*70)
    print("INTEGRATION TEST SUMMARY")
    print("="*70)
    
    for test_name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"  {status}: {test_name}")
    
    all_passed = all(result[1] for result in results)
    
    print("\n" + "="*70)
    if all_passed:
        print("✅ ALL TESTS PASSED - PRODUCTION READY")
    else:
        print("❌ SOME TESTS FAILED - REVIEW REQUIRED")
    print("="*70 + "\n")
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
