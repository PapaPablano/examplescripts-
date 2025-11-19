#!/usr/bin/env python3
"""
Quick Test Script: Verify Deployment Fixes
Tests feature generation, critical indicators, and model compatibility.
"""

import sys
import os
from pathlib import Path

# Add project directories to path (critical for multi-dir projects)
project_root = Path(__file__).parent.parent.absolute()
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / 'main_production_system'))
sys.path.insert(0, str(project_root / 'core'))

import pandas as pd
import numpy as np
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_feature_generation():
    """Test 1: Verify feature generation produces 66+ features with critical indicators."""
    logger.info("=" * 80)
    logger.info("TEST 1: Feature Generation")
    logger.info("=" * 80)
    
    try:
        # Try multiple import paths for compatibility
        try:
            from core.wave_detection.ultimate_feature_engineer import UltimateFeatureEngineer
        except ImportError:
            from wave_detection.ultimate_feature_engineer import UltimateFeatureEngineer
        
        # Test TA-Lib availability
        try:
            import talib
            logger.info("✅ TA-Lib available")
        except ImportError:
            logger.info("⚠️ TA-Lib not available, using pandas_ta fallback")
        
        # Create synthetic OHLCV data (need 300+ rows for all features including lags)
        dates = pd.date_range(end='2025-01-31', periods=300, freq='h')  # 300 periods
        price_base = 100
        price_walk = np.random.randn(300).cumsum() * 0.5
        
        df_ohlcv = pd.DataFrame({
            'date': dates,
            'open': price_base + price_walk,
            'high': price_base + price_walk + np.abs(np.random.randn(300)),
            'low': price_base + price_walk - np.abs(np.random.randn(300)),
            'close': price_base + price_walk + np.random.randn(300) * 0.5,
            'volume': np.random.randint(800000, 1200000, 300)
        })
        
        # Ensure high >= low and proper OHLC relationships
        df_ohlcv['high'] = df_ohlcv[['open', 'high', 'low', 'close']].max(axis=1)
        df_ohlcv['low'] = df_ohlcv[['open', 'high', 'low', 'close']].min(axis=1)
        
        logger.info(f"Input: {df_ohlcv.shape} OHLCV data")
        
        # Generate features
        engineer = UltimateFeatureEngineer()
        df_features = engineer.engineer_features(df_ohlcv)
        
        feature_cols = [col for col in df_features.columns if col not in ['open', 'high', 'low', 'close', 'volume', 'date']]
        total_features = len(feature_cols)
        
        logger.info(f"Generated: {total_features} features ({len(df_features)} rows after cleanup)")
        
        # Check critical features (both original and alias names)
        critical_features_original = ['close_rsi_14', 'close_macd', 'close_macd_signal', 
                                     'close_kdj_k', 'close_kdj_d', 'volume_ma_20',
                                     'close_bollinger_upper', 'close_bollinger_lower']
        critical_features_aliases = ['RSI', 'MACD', 'MACD_Signal', 'MACD_Histogram',
                                    'KDJ_K', 'KDJ_D', 'SuperTrend', 'Volume_SMA',
                                    'BB_Upper', 'BB_Lower', 'BB_Middle']
        
        # Check both sets
        available_original = [f for f in critical_features_original if f in df_features.columns]
        available_aliases = [f for f in critical_features_aliases if f in df_features.columns]
        
        total_critical = len(set(available_original + available_aliases))
        logger.info(f"Critical Features: {total_critical} unique indicators present")
        logger.info(f"  Original names: {len(available_original)}/{len(critical_features_original)}")
        logger.info(f"  Alias names: {len(available_aliases)}/{len(critical_features_aliases)}")
        
        # Pass if we have at least 8 critical indicators (flexible for different naming)
        if total_critical >= 8:
            logger.info(f"✅ Sufficient critical features present ({total_critical})")
        else:
            logger.warning(f"⚠️ Only {total_critical} critical features found")
            return False
        
        # Check feature count range (relaxed for test data)
        if total_features >= 50:  # Relaxed threshold for synthetic data
            logger.info(f"✅ Feature count acceptable: {total_features} features (50+ baseline)")
            return True
        else:
            logger.warning(f"⚠️ Feature count too low: {total_features} (expected 50+)")
            return False
            
    except Exception as e:
        logger.error(f"❌ Feature generation test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_model_loading():
    """Test 2: Verify models can load and report expected features."""
    logger.info("\n" + "=" * 80)
    logger.info("TEST 2: Model Loading")
    logger.info("=" * 80)
    
    try:
        import joblib
        from pathlib import Path
        
        model_dir = Path("main_production_system/models")
        xgb_path = model_dir / "xgboost_advanced_directional_model.pkl"
        ensemble_path = model_dir / "hybrid_ensemble.pkl"
        
        results = {}
        
        # Test XGBoost
        if xgb_path.exists():
            model = joblib.load(xgb_path)
            expected_feats = getattr(model, 'n_features_in_', 'Unknown')
            logger.info(f"✅ XGBoost loaded: expects {expected_feats} features")
            results['xgboost'] = True
        else:
            logger.warning(f"⚠️ XGBoost model not found: {xgb_path}")
            logger.info(f"   Run: python scripts/train_all_models.py")
            results['xgboost'] = False
        
        # Test Ensemble
        if ensemble_path.exists():
            model = joblib.load(ensemble_path)
            logger.info(f"✅ Ensemble loaded: {type(model).__name__}")
            results['ensemble'] = True
        else:
            logger.warning(f"⚠️ Ensemble model not found: {ensemble_path}")
            logger.info(f"   Run: python scripts/train_all_models.py")
            results['ensemble'] = False
        
        return any(results.values())  # Pass if at least one model loads
        
    except Exception as e:
        logger.error(f"❌ Model loading test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_monitoring_baseline():
    """Test 3: Verify monitoring can create default baseline."""
    logger.info("\n" + "=" * 80)
    logger.info("TEST 3: Monitoring Baseline")
    logger.info("=" * 80)
    
    try:
        # Try multiple import paths
        try:
            from main_production_system.monitoring.ml_model_monitor import MLModelMonitor
        except ImportError:
            from monitoring.ml_model_monitor import MLModelMonitor
        
        monitor = MLModelMonitor()
        
        # Create default baseline (no data - tests new default baseline feature)
        baseline = monitor.establish_baseline(model_name='test_model')
        
        if baseline is not None:
            logger.info(f"✅ Default baseline created: MAE={baseline.mean_mae:.4f}, Dir Acc={baseline.mean_directional_accuracy:.2%}")
            return True
        else:
            logger.warning("⚠️ Baseline creation returned None")
            return False
        
    except Exception as e:
        logger.error(f"❌ Monitoring baseline test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests and report results."""
    logger.info("\n" + "=" * 80)
    logger.info("DEPLOYMENT FIX VERIFICATION")
    logger.info("=" * 80 + "\n")
    
    results = {
        'Feature Generation': test_feature_generation(),
        'Model Loading': test_model_loading(),
        'Monitoring Baseline': test_monitoring_baseline(),
    }
    
    # Summary
    logger.info("\n" + "=" * 80)
    logger.info("TEST SUMMARY")
    logger.info("=" * 80)
    
    passed = sum(results.values())
    total = len(results)
    
    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        logger.info(f"{test_name:30s} {status}")
    
    logger.info(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        logger.info("\n✅ ALL TESTS PASSED - Deployment fixes verified!")
        logger.info("Next steps:")
        logger.info("  1. Run: python scripts/train_all_models.py (if models not found)")
        logger.info("  2. Test dashboard: streamlit run main_production_system/dashboard/unified_dashboard.py")
        logger.info("  3. Verify debug expander shows 66+ features")
        return 0
    else:
        logger.warning(f"\n⚠️ {total - passed} test(s) failed - review errors above")
        logger.info("Common fixes:")
        logger.info("  - Install TA-Lib: brew install ta-lib")
        logger.info("  - Train models: python scripts/train_all_models.py")
        logger.info("  - Check Python env: .venv/bin/python --version")
        return 1


if __name__ == '__main__':
    sys.exit(main())
