"""
Comprehensive Provider and Model Integration Test Suite

Tests every provider and model integration with granular logging, version tracking,
and change history recording.

Providers Tested:
- Polygon.io (primary)
- Alpha Vantage (secondary)
- Yahoo Finance (free fallback)
- Finnhub (optional)

Models Tested:
- ARIMA-GARCH forecasting
- XGBoost ML predictions
- Hybrid Ensemble (XGBoost + ARIMA-GARCH)
- Regime Adaptive Ensemble
- Wave Detection (if available)

Author: ML Analysis Platform Team
Created: 2025-01-27
Updated: 2025-01-27 - Comprehensive provider and model testing with version tracking
"""

import os
import sys
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from pathlib import Path
import traceback

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import version tracking
try:
    from main_production_system.core.version_tracker import (
        VersionTracker,
        ChangeHistoryTracker,
        VersionedLogFormatter,
        get_version_tracker,
        get_change_tracker
    )
    VERSION_TRACKING_AVAILABLE = True
except ImportError:
    VERSION_TRACKING_AVAILABLE = False
    print("⚠️  Version tracking not available - using basic logging")


# Setup versioned logging
version_tracker = get_version_tracker() if VERSION_TRACKING_AVAILABLE else None
change_tracker = get_change_tracker() if VERSION_TRACKING_AVAILABLE else None

# Configure logger with version tags
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

if VERSION_TRACKING_AVAILABLE and version_tracker:
    handler = logging.StreamHandler()
    formatter = VersionedLogFormatter(component="test_suite", source="test_polygon_model_integration")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
else:
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )


# Test configuration
TEST_SYMBOLS = ['AAPL', 'MSFT', 'GOOGL']
TEST_INTERVALS = ['daily', '1d', '4h']
TEST_DAYS = 365


class TestResult:
    """Container for test results with detailed metadata."""
    
    def __init__(self, test_name: str, component: str, source: str):
        self.test_name = test_name
        self.component = component
        self.source = source
        self.success = False
        self.duration_seconds = 0.0
        self.error_message: Optional[str] = None
        self.error_traceback: Optional[str] = None
        self.metrics: Dict[str, Any] = {}
        self.version_info: Dict[str, Any] = {}
        self.timestamp = datetime.now().isoformat()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'test_name': self.test_name,
            'component': self.component,
            'source': self.source,
            'success': self.success,
            'duration_seconds': self.duration_seconds,
            'error_message': self.error_message,
            'metrics': self.metrics,
            'version_info': self.version_info,
            'timestamp': self.timestamp
        }


def log_test_result(result: TestResult, logger_instance: logging.Logger):
    """Log test result with version tags."""
    version_tag = ""
    if VERSION_TRACKING_AVAILABLE and version_tracker:
        version_tag = version_tracker.format_version_tag(result.component)
    
    if result.success:
        logger_instance.info(
            f"[{result.test_name}] ✅ PASSED | Component: {result.component} | "
            f"Duration: {result.duration_seconds:.2f}s | {version_tag}"
        )
        if result.metrics:
            logger_instance.debug(f"Metrics: {result.metrics}")
    else:
        logger_instance.error(
            f"[{result.test_name}] ❌ FAILED | Component: {result.component} | "
            f"Error: {result.error_message} | {version_tag}"
        )
        if result.error_traceback:
            logger_instance.debug(f"Traceback: {result.error_traceback}")


def record_test_result(result: TestResult):
    """Record test result to change history."""
    if not change_tracker:
        return
    
    action = f"test_{result.test_name}"
    result_str = "success" if result.success else "failure"
    
    details = {
        'duration_seconds': result.duration_seconds,
        'metrics': result.metrics,
        'error_message': result.error_message
    }
    
    change_tracker.record_change(
        component=result.component,
        action=action,
        details=details,
        source=result.source,
        result=result_str
    )


# ============================================================================
# PROVIDER TESTS
# ============================================================================

def test_polygon_provider(symbol: str = "AAPL", days: int = 365) -> TestResult:
    """Test Polygon.io data provider."""
    result = TestResult(
        test_name="polygon_provider",
        component="data_provider_polygon",
        source="test_suite"
    )
    
    start_time = datetime.now()
    
    try:
        from src.option_analysis.data_providers import PolygonProvider
        from src.option_analysis.config import DataProviderConfig
        
        api_key = DataProviderConfig.get_polygon_key()
        if not api_key:
            raise ValueError("Polygon API key not configured")
        
        provider = PolygonProvider(api_key=api_key)
        
        end = datetime.now()
        start = end - timedelta(days=days)
        
        logger.info(f"Testing Polygon provider for {symbol}...")
        df = provider.fetch(symbol, start, end, 'daily')
        
        # Validate data
        assert len(df) > 0, "Empty dataframe returned"
        assert 'timestamp' in df.columns or 'Date' in df.columns, "Missing timestamp column"
        required_cols = ['open', 'high', 'low', 'close', 'volume']
        assert all(col in df.columns for col in required_cols), "Missing OHLCV columns"
        
        result.metrics = {
            'rows': len(df),
            'columns': list(df.columns),
            'date_range': {
                'start': str(df.iloc[0]['timestamp']) if 'timestamp' in df.columns else str(df.index[0]),
                'end': str(df.iloc[-1]['timestamp']) if 'timestamp' in df.columns else str(df.index[-1])
            },
            'data_quality': {
                'null_count': int(df.isnull().sum().sum()),
                'zero_volume_count': int((df['volume'] == 0).sum()) if 'volume' in df.columns else 0
            }
        }
        
        result.success = True
        
    except Exception as e:
        result.error_message = str(e)
        result.error_traceback = traceback.format_exc()
        result.success = False
    
    finally:
        result.duration_seconds = (datetime.now() - start_time).total_seconds()
        if VERSION_TRACKING_AVAILABLE and version_tracker:
            result.version_info = version_tracker.get_version_info("data_provider_polygon")
    
    return result


def test_alpha_vantage_provider(symbol: str = "AAPL", days: int = 365) -> TestResult:
    """Test Alpha Vantage data provider."""
    result = TestResult(
        test_name="alpha_vantage_provider",
        component="data_provider_alpha_vantage",
        source="test_suite"
    )
    
    start_time = datetime.now()
    
    try:
        from src.option_analysis.data_providers import AlphaVantageProvider
        from src.option_analysis.config import DataProviderConfig
        
        api_key = DataProviderConfig.ALPHA_VANTAGE_KEY
        if not api_key:
            logger.warning("Alpha Vantage API key not configured - skipping test")
            result.success = False
            result.error_message = "API key not configured"
            return result
        
        provider = AlphaVantageProvider(api_key=api_key)
        
        end = datetime.now()
        start = end - timedelta(days=days)
        
        logger.info(f"Testing Alpha Vantage provider for {symbol}...")
        df = provider.fetch(symbol, start, end, 'daily')
        
        # Validate data
        assert len(df) > 0, "Empty dataframe returned"
        assert 'timestamp' in df.columns, "Missing timestamp column"
        required_cols = ['open', 'high', 'low', 'close', 'volume']
        assert all(col in df.columns for col in required_cols), "Missing OHLCV columns"
        
        result.metrics = {
            'rows': len(df),
            'columns': list(df.columns),
            'date_range': {
                'start': str(df.iloc[0]['timestamp']),
                'end': str(df.iloc[-1]['timestamp'])
            }
        }
        
        result.success = True
        
    except Exception as e:
        result.error_message = str(e)
        result.error_traceback = traceback.format_exc()
        result.success = False
    
    finally:
        result.duration_seconds = (datetime.now() - start_time).total_seconds()
        if VERSION_TRACKING_AVAILABLE and version_tracker:
            result.version_info = version_tracker.get_version_info("data_provider_alpha_vantage")
    
    return result


def test_yahoo_finance_provider(symbol: str = "AAPL", days: int = 365) -> TestResult:
    """Test Yahoo Finance data provider."""
    result = TestResult(
        test_name="yahoo_finance_provider",
        component="data_provider_yahoo_finance",
        source="test_suite"
    )
    
    start_time = datetime.now()
    
    try:
        from src.option_analysis.data_providers import YahooFinanceProvider
        
        provider = YahooFinanceProvider()
        
        end = datetime.now()
        start = end - timedelta(days=days)
        
        logger.info(f"Testing Yahoo Finance provider for {symbol}...")
        df = provider.fetch(symbol, start, end, 'daily')
        
        # Validate data
        assert len(df) > 0, "Empty dataframe returned"
        assert 'timestamp' in df.columns, "Missing timestamp column"
        required_cols = ['open', 'high', 'low', 'close', 'volume']
        assert all(col in df.columns for col in required_cols), "Missing OHLCV columns"
        
        result.metrics = {
            'rows': len(df),
            'columns': list(df.columns),
            'date_range': {
                'start': str(df.iloc[0]['timestamp']),
                'end': str(df.iloc[-1]['timestamp'])
            }
        }
        
        result.success = True
        
    except Exception as e:
        result.error_message = str(e)
        result.error_traceback = traceback.format_exc()
        result.success = False
    
    finally:
        result.duration_seconds = (datetime.now() - start_time).total_seconds()
        if VERSION_TRACKING_AVAILABLE and version_tracker:
            result.version_info = version_tracker.get_version_info("data_provider_yahoo_finance")
    
    return result


def test_finnhub_provider(symbol: str = "AAPL", days: int = 365) -> TestResult:
    """Test Finnhub data provider (optional)."""
    result = TestResult(
        test_name="finnhub_provider",
        component="data_provider_finnhub",
        source="test_suite"
    )
    
    start_time = datetime.now()
    
    try:
        from src.option_analysis.data_providers import FinnhubProvider
        from src.option_analysis.config import DataProviderConfig
        
        api_key = getattr(DataProviderConfig, 'FINNHUB_KEY', None) or os.getenv('FINNHUB_API_KEY')
        if not api_key:
            logger.warning("Finnhub API key not configured - skipping test")
            result.success = False
            result.error_message = "API key not configured"
            return result
        
        provider = FinnhubProvider(api_key=api_key)
        
        end = datetime.now()
        start = end - timedelta(days=min(days, 365))  # Finnhub free tier limited
        
        logger.info(f"Testing Finnhub provider for {symbol}...")
        df = provider.fetch(symbol, start, end, 'daily')
        
        # Validate data
        assert len(df) > 0, "Empty dataframe returned"
        
        result.metrics = {
            'rows': len(df),
            'columns': list(df.columns)
        }
        
        result.success = True
        
    except ImportError:
        logger.warning("Finnhub provider not available - skipping test")
        result.success = False
        result.error_message = "Provider not available"
    except Exception as e:
        result.error_message = str(e)
        result.error_traceback = traceback.format_exc()
        result.success = False
    
    finally:
        result.duration_seconds = (datetime.now() - start_time).total_seconds()
        if VERSION_TRACKING_AVAILABLE and version_tracker:
            result.version_info = version_tracker.get_version_info("data_provider_finnhub")
    
    return result


def test_provider_manager_autofallback() -> TestResult:
    """Test DataProviderManager with automatic fallback."""
    result = TestResult(
        test_name="provider_manager_autofallback",
        component="data_provider_manager",
        source="test_suite"
    )
    
    start_time = datetime.now()
    
    try:
        from src.option_analysis.data_providers import DataProviderManager
        from src.option_analysis.config import DataProviderConfig
        
        manager = DataProviderManager(
            alpha_vantage_key=DataProviderConfig.ALPHA_VANTAGE_KEY,
            polygon_key=DataProviderConfig.POLYGON_KEY
        )
        
        end = datetime.now()
        start = end - timedelta(days=30)
        
        logger.info("Testing DataProviderManager auto-fallback...")
        df = manager.fetch('AAPL', start, end, 'daily')
        
        assert len(df) > 0, "Empty dataframe returned"
        
        result.metrics = {
            'rows': len(df),
            'provider_used': getattr(manager, '_last_provider_used', 'unknown')
        }
        
        result.success = True
        
    except Exception as e:
        result.error_message = str(e)
        result.error_traceback = traceback.format_exc()
        result.success = False
    
    finally:
        result.duration_seconds = (datetime.now() - start_time).total_seconds()
        if VERSION_TRACKING_AVAILABLE and version_tracker:
            result.version_info = version_tracker.get_version_info("data_provider_manager")
    
    return result


# ============================================================================
# MODEL INTEGRATION TESTS
# ============================================================================

def test_arima_garch_integration(symbol: str = "AAPL", days: int = 365) -> TestResult:
    """Test ARIMA-GARCH forecasting model integration."""
    result = TestResult(
        test_name="arima_garch_integration",
        component="model_arima_garch",
        source="test_suite"
    )
    
    start_time = datetime.now()
    
    try:
        from src.option_analysis.forecasting import ARIMAGARCHForecaster
        from src.option_analysis.data_providers import DataProviderManager
        from src.option_analysis.config import DataProviderConfig
        
        # Fetch data
        manager = DataProviderManager(
            alpha_vantage_key=DataProviderConfig.ALPHA_VANTAGE_KEY,
            polygon_key=DataProviderConfig.POLYGON_KEY
        )
        
        end = datetime.now()
        start = end - timedelta(days=days)
        
        logger.info(f"Testing ARIMA-GARCH integration for {symbol}...")
        df = manager.fetch(symbol, start, end, 'daily')
        
        if len(df) < 100:
            raise ValueError(f"Insufficient data: {len(df)} rows (minimum 100 required)")
        
        # Prepare price series
        if 'timestamp' in df.columns:
            df = df.set_index('timestamp')
        
        price_series = df['close'].dropna()
        
        # Fit ARIMA-GARCH model
        forecaster = ARIMAGARCHForecaster(
            arima_order=(1, 1, 1),
            garch_order=(1, 1),
            distribution='studentst'
        )
        
        fitted_model = forecaster.fit(price_series)
        
        # Generate forecast
        forecast = fitted_model.forecast(horizon=5)
        
        assert 'mean' in forecast, "Forecast missing 'mean'"
        assert 'volatility' in forecast, "Forecast missing 'volatility'"
        assert len(forecast['mean']) == 5, "Forecast horizon incorrect"
        
        result.metrics = {
            'training_points': len(price_series),
            'forecast_horizon': 5,
            'forecast_mean_range': {
                'min': float(forecast['mean'].min()),
                'max': float(forecast['mean'].max())
            },
            'information_criteria': fitted_model.information_criteria
        }
        
        result.success = True
        
    except Exception as e:
        result.error_message = str(e)
        result.error_traceback = traceback.format_exc()
        result.success = False
    
    finally:
        result.duration_seconds = (datetime.now() - start_time).total_seconds()
        if VERSION_TRACKING_AVAILABLE and version_tracker:
            result.version_info = version_tracker.get_version_info("model_arima_garch")
    
    return result


def test_xgboost_integration(symbol: str = "AAPL", days: int = 365) -> TestResult:
    """Test XGBoost ML model integration."""
    result = TestResult(
        test_name="xgboost_integration",
        component="model_xgboost",
        source="test_suite"
    )
    
    start_time = datetime.now()
    
    try:
        from main_production_system.core.data_processor import DataProcessor
        from main_production_system.core.legacy_feature_engineer import LegacyFeatureEngineer
        from main_production_system.dashboard.core.model_manager import load_ml_models, predict_signal
        from src.option_analysis.data_providers import DataProviderManager
        from src.option_analysis.config import DataProviderConfig
        
        # Fetch data
        manager = DataProviderManager(
            alpha_vantage_key=DataProviderConfig.ALPHA_VANTAGE_KEY,
            polygon_key=DataProviderConfig.POLYGON_KEY
        )
        
        end = datetime.now()
        start = end - timedelta(days=days)
        
        logger.info(f"Testing XGBoost integration for {symbol}...")
        df = manager.fetch(symbol, start, end, 'daily')
        
        if len(df) < 100:
            raise ValueError(f"Insufficient data: {len(df)} rows (minimum 100 required)")
        
        # Process data and engineer features
        processor = DataProcessor()
        df_processed = processor.process(df)
        
        feature_engine = LegacyFeatureEngineer()
        df_features = feature_engine.create_features(df_processed, include_kdj=True)
        
        if len(df_features) < 50:
            raise ValueError(f"Insufficient features: {len(df_features)} rows")
        
        # Load models and predict
        models = load_ml_models()
        
        if not models:
            raise ValueError("No ML models loaded")
        
        # Get recent features for prediction
        recent_features = df_features.tail(1)
        
        prediction = predict_signal(recent_features, models, df_ohlcv=df_processed.tail(1))
        
        assert prediction is not None, "Prediction returned None"
        
        result.metrics = {
            'feature_count': len(df_features.columns),
            'data_points': len(df_features),
            'prediction_available': prediction is not None,
            'models_loaded': len(models) if models else 0
        }
        
        if isinstance(prediction, dict):
            result.metrics.update({
                'signal': prediction.get('signal', 'unknown'),
                'confidence': prediction.get('confidence', 0.0)
            })
        
        result.success = True
        
    except Exception as e:
        result.error_message = str(e)
        result.error_traceback = traceback.format_exc()
        result.success = False
    
    finally:
        result.duration_seconds = (datetime.now() - start_time).total_seconds()
        if VERSION_TRACKING_AVAILABLE and version_tracker:
            result.version_info = version_tracker.get_version_info("model_xgboost")
    
    return result


def test_hybrid_ensemble_integration(symbol: str = "AAPL", days: int = 365) -> TestResult:
    """Test Hybrid Ensemble (XGBoost + ARIMA-GARCH) integration."""
    result = TestResult(
        test_name="hybrid_ensemble_integration",
        component="model_hybrid_ensemble",
        source="test_suite"
    )
    
    start_time = datetime.now()
    
    try:
        from main_production_system.core.hybrid_ensemble import HybridEnsemble
        from src.option_analysis.data_providers import DataProviderManager
        from src.option_analysis.config import DataProviderConfig
        
        # Fetch data
        manager = DataProviderManager(
            alpha_vantage_key=DataProviderConfig.ALPHA_VANTAGE_KEY,
            polygon_key=DataProviderConfig.POLYGON_KEY
        )
        
        end = datetime.now()
        start = end - timedelta(days=days)
        
        logger.info(f"Testing Hybrid Ensemble integration for {symbol}...")
        df = manager.fetch(symbol, start, end, 'daily')
        
        if len(df) < 100:
            raise ValueError(f"Insufficient data: {len(df)} rows (minimum 100 required)")
        
        # Initialize ensemble
        ensemble = HybridEnsemble()
        
        # Try to load models
        xgboost_path = Path("xgboost_tuned_model.pkl")
        if xgboost_path.exists():
            ensemble.load_models(xgboost_path)
        
        # Process data (simplified - would normally use full pipeline)
        if 'timestamp' in df.columns:
            df = df.set_index('timestamp')
        
        result.metrics = {
            'data_points': len(df),
            'ensemble_weights': ensemble.config.get('ensemble_weights', {}),
            'xgboost_loaded': ensemble.xgboost_model is not None,
            'arima_classifier_loaded': ensemble.arima_classifier is not None
        }
        
        result.success = True
        
    except Exception as e:
        result.error_message = str(e)
        result.error_traceback = traceback.format_exc()
        result.success = False
    
    finally:
        result.duration_seconds = (datetime.now() - start_time).total_seconds()
        if VERSION_TRACKING_AVAILABLE and version_tracker:
            result.version_info = version_tracker.get_version_info("model_hybrid_ensemble")
    
    return result


def test_regime_adaptive_integration(symbol: str = "AAPL", days: int = 365) -> TestResult:
    """Test Regime Adaptive Ensemble integration."""
    result = TestResult(
        test_name="regime_adaptive_integration",
        component="model_regime_adaptive",
        source="test_suite"
    )
    
    start_time = datetime.now()
    
    try:
        from main_production_system.core.regime_specific_ensemble import RegimeSpecificEnsemble
        from src.option_analysis.data_providers import DataProviderManager
        from src.option_analysis.config import DataProviderConfig
        
        # Fetch data
        manager = DataProviderManager(
            alpha_vantage_key=DataProviderConfig.ALPHA_VANTAGE_KEY,
            polygon_key=DataProviderConfig.POLYGON_KEY
        )
        
        end = datetime.now()
        start = end - timedelta(days=days)
        
        logger.info(f"Testing Regime Adaptive integration for {symbol}...")
        df = manager.fetch(symbol, start, end, 'daily')
        
        if len(df) < 100:
            raise ValueError(f"Insufficient data: {len(df)} rows (minimum 100 required)")
        
        # Try to load regime-specific ensemble
        ensemble_path = Path("models/regime_specific")
        ensemble = RegimeSpecificEnsemble(str(ensemble_path))
        
        models_loaded = ensemble.load_models()
        
        result.metrics = {
            'data_points': len(df),
            'models_loaded': models_loaded,
            'regime_types': ['trending', 'ranging', 'high_vol'] if models_loaded else []
        }
        
        result.success = models_loaded
        
    except ImportError:
        logger.warning("Regime Adaptive Ensemble not available - skipping test")
        result.success = False
        result.error_message = "Component not available"
    except Exception as e:
        result.error_message = str(e)
        result.error_traceback = traceback.format_exc()
        result.success = False
    
    finally:
        result.duration_seconds = (datetime.now() - start_time).total_seconds()
        if VERSION_TRACKING_AVAILABLE and version_tracker:
            result.version_info = version_tracker.get_version_info("model_regime_adaptive")
    
    return result


def test_wave_detection_integration(symbol: str = "AAPL", days: int = 365) -> TestResult:
    """Test Wave Detection integration (if available)."""
    result = TestResult(
        test_name="wave_detection_integration",
        component="model_wave_detection",
        source="test_suite"
    )
    
    start_time = datetime.now()
    
    try:
        from core.wave_detection.enhanced_wave_detector import EnhancedWaveDetector
        from src.option_analysis.data_providers import DataProviderManager
        from src.option_analysis.config import DataProviderConfig
        
        # Fetch data
        manager = DataProviderManager(
            alpha_vantage_key=DataProviderConfig.ALPHA_VANTAGE_KEY,
            polygon_key=DataProviderConfig.POLYGON_KEY
        )
        
        end = datetime.now()
        start = end - timedelta(days=days)
        
        logger.info(f"Testing Wave Detection integration for {symbol}...")
        df = manager.fetch(symbol, start, end, 'daily')
        
        if len(df) < 100:
            raise ValueError(f"Insufficient data: {len(df)} rows (minimum 100 required)")
        
        # Initialize wave detector
        detector = EnhancedWaveDetector()
        
        # Prepare data
        if 'timestamp' in df.columns:
            df = df.set_index('timestamp')
        
        # Detect waves
        waves = detector.detect_waves(df)
        
        result.metrics = {
            'data_points': len(df),
            'waves_detected': len(waves) if waves is not None else 0
        }
        
        result.success = True
        
    except ImportError:
        logger.warning("Wave Detection not available - skipping test")
        result.success = False
        result.error_message = "Component not available"
    except Exception as e:
        result.error_message = str(e)
        result.error_traceback = traceback.format_exc()
        result.success = False
    
    finally:
        result.duration_seconds = (datetime.now() - start_time).total_seconds()
        if VERSION_TRACKING_AVAILABLE and version_tracker:
            result.version_info = version_tracker.get_version_info("model_wave_detection")
    
    return result


# ============================================================================
# MAIN TEST RUNNER
# ============================================================================

def run_all_tests() -> Dict[str, Any]:
    """Run comprehensive test suite."""
    logger.info("=" * 80)
    logger.info("COMPREHENSIVE PROVIDER AND MODEL INTEGRATION TEST SUITE")
    logger.info("=" * 80)
    
    if VERSION_TRACKING_AVAILABLE:
        version_info = version_tracker.get_version_info("test_suite")
        logger.info(f"Test Suite Version: {version_info.get('git_hash', 'unknown')[:8]}")
        logger.info(f"Branch: {version_info.get('git_branch', 'unknown')}")
    
    all_results: List[TestResult] = []
    
    # Provider Tests
    logger.info("\n" + "=" * 80)
    logger.info("PROVIDER TESTS")
    logger.info("=" * 80)
    
    all_results.append(test_polygon_provider())
    all_results.append(test_alpha_vantage_provider())
    all_results.append(test_yahoo_finance_provider())
    all_results.append(test_finnhub_provider())
    all_results.append(test_provider_manager_autofallback())
    
    # Model Integration Tests
    logger.info("\n" + "=" * 80)
    logger.info("MODEL INTEGRATION TESTS")
    logger.info("=" * 80)
    
    all_results.append(test_arima_garch_integration())
    all_results.append(test_xgboost_integration())
    all_results.append(test_hybrid_ensemble_integration())
    all_results.append(test_regime_adaptive_integration())
    all_results.append(test_wave_detection_integration())
    
    # Log and record all results
    logger.info("\n" + "=" * 80)
    logger.info("TEST RESULTS SUMMARY")
    logger.info("=" * 80)
    
    passed = 0
    failed = 0
    
    for result in all_results:
        log_test_result(result, logger)
        record_test_result(result)
        
        if result.success:
            passed += 1
        else:
            failed += 1
    
    summary = {
        'total_tests': len(all_results),
        'passed': passed,
        'failed': failed,
        'success_rate': passed / len(all_results) * 100 if all_results else 0,
        'results': [r.to_dict() for r in all_results],
        'timestamp': datetime.now().isoformat()
    }
    
    logger.info(f"\nTotal: {summary['total_tests']} | Passed: {passed} | Failed: {failed}")
    logger.info(f"Success Rate: {summary['success_rate']:.1f}%")
    
    # Generate change history report
    if change_tracker:
        logger.info("\n" + "=" * 80)
        logger.info("RECENT CHANGE HISTORY")
        logger.info("=" * 80)
        report = change_tracker.generate_change_report()
        logger.info("\n" + report)
    
    return summary


if __name__ == "__main__":
    try:
        summary = run_all_tests()
        
        # Exit with appropriate code
        exit_code = 0 if summary['failed'] == 0 else 1
        sys.exit(exit_code)
        
    except KeyboardInterrupt:
        logger.error("Tests interrupted by user")
        sys.exit(130)
    except Exception as e:
        logger.error(f"Test suite failed with error: {e}")
        traceback.print_exc()
        sys.exit(1)
