#!/usr/bin/env python3
"""
Test Walk-Forward Validation Implementation

This script validates the fixed walk-forward validation system with proper
multi-step forecasting for both ARIMA-GARCH and XGBoost components.
"""

import sys
import logging
from pathlib import Path
import pandas as pd
import numpy as np
from datetime import datetime

# Add the main production system to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'main_production_system'))

from core.walk_forward_validation import WalkForwardValidator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_sample_data(ticker: str = 'CRWD') -> pd.DataFrame:
    """Load sample data for testing."""
    # Primary source: walk-foward-csv folder
    walk_forward_dir = Path('/Users/ericpeterson/ml_analysis_platform/walk-foward-csv')
    
    # Try multiple naming patterns in the new folder
    data_paths = [
        walk_forward_dir / f'NASDAQ_{ticker}_2019_2021.csv',
        walk_forward_dir / f'NASDAQ_{ticker}, 120_*.csv',  # Use glob pattern
        walk_forward_dir / f'NYSE_{ticker}, 120_*.csv',
        walk_forward_dir / f'NASDAQ_{ticker}, 240_*.csv',
    ]
    
    # Also check for files using glob patterns
    for pattern in [f'*{ticker}*.csv']:
        matching_files = list(walk_forward_dir.glob(pattern))
        if matching_files:
            data_paths.insert(0, matching_files[0])
    
    # Fallback to original paths
    fallback_paths = [
        Path(f'src/option_analysis/samplefiles/NASDAQ_{ticker}, 60_34484.csv'),
        Path(f'{ticker}_daily.csv'),
        Path(f'data/{ticker}_daily.csv'),
        Path(f'NASDAQ_{ticker}, 1D_1b5fb.csv'),
        Path(f'NASDAQ_{ticker}, 240_93e30.csv')
    ]
    
    all_paths = data_paths + fallback_paths
    
    for data_path in all_paths:
        if data_path.exists():
            logger.info(f"Loading data from: {data_path}")
            df = pd.read_csv(data_path)
            
            # Handle timestamp column - prioritize 'timestamp' if it's a datetime string
            if 'timestamp' in df.columns and df['timestamp'].dtype == 'object':
                df['timestamp'] = pd.to_datetime(df['timestamp'])
            elif 'time' in df.columns:
                df['timestamp'] = pd.to_datetime(df['time'], unit='s', utc=True)
            elif 'date' in df.columns:
                df['timestamp'] = pd.to_datetime(df['date'], utc=True)
            
            # Ensure we have OHLC data
            required_cols = ['open', 'high', 'low', 'close']
            if all(col in df.columns for col in required_cols):
                df = df.sort_values('timestamp').reset_index(drop=True)
                logger.info(f"✓ Loaded {len(df)} data points for {ticker}")
                return df
            else:
                logger.warning(f"Missing required columns in {data_path}")
                continue
    
    # If no data found, create synthetic data for testing
    logger.warning("No real data found, creating synthetic data for testing")
    dates = pd.date_range('2023-01-01', periods=500, freq='D')
    np.random.seed(42)
    
    # Generate realistic price data with trend and volatility
    returns = np.random.normal(0.001, 0.02, len(dates))  # Daily returns
    prices = 100 * np.exp(np.cumsum(returns))  # Starting at $100
    
    df = pd.DataFrame({
        'timestamp': dates,
        'open': prices * (1 + np.random.normal(0, 0.005, len(dates))),
        'high': prices * (1 + np.abs(np.random.normal(0, 0.01, len(dates)))),
        'low': prices * (1 - np.abs(np.random.normal(0, 0.01, len(dates)))),
        'close': prices,
        'volume': np.random.randint(1000000, 5000000, len(dates))
    })
    
    # Ensure high >= max(open, close) and low <= min(open, close)
    df['high'] = np.maximum(df['high'], np.maximum(df['open'], df['close']))
    df['low'] = np.minimum(df['low'], np.minimum(df['open'], df['close']))
    
    logger.info(f"✓ Created synthetic data: {len(df)} points for {ticker}")
    return df


def test_basic_validation():
    """Test basic walk-forward validation functionality."""
    logger.info("\n" + "="*70)
    logger.info("TESTING BASIC WALK-FORWARD VALIDATION")
    logger.info("="*70)
    
    # Load data
    data = load_sample_data('CRWD')
    
    # Initialize validator with production parameters
    validator = WalkForwardValidator(
        initial_train_size=200,  # Production parameter
        test_size=15,           # 15-day test windows
        step_size=5,            # Step forward 5 days each time
        window_type='expanding'
    )
    
    try:
        # Run validation
        summary = validator.validate_ensemble(
            data=data,
            ticker='CRWD',
            ensemble=None,  # Will use fallback forecasts
            save_results=True
        )
        
        # Validate results
        assert summary.total_windows > 0, "No validation windows completed"
        assert summary.mean_mae > 0, "Invalid MAE value"
        assert 0 <= summary.mean_directional_accuracy <= 100, "Invalid directional accuracy"
        
        logger.info(f"\n✓ BASIC VALIDATION PASSED")
        logger.info(f"  Windows tested: {summary.total_windows}")
        logger.info(f"  Mean MAE: {summary.mean_mae:.2f}")
        logger.info(f"  Mean Directional Accuracy: {summary.mean_directional_accuracy:.1f}%")
        logger.info(f"  Stable windows: {summary.stable_windows}")
        logger.info(f"  Volatile windows: {summary.volatile_windows}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Basic validation failed: {e}")
        return False


def test_forecast_lengths():
    """Test that forecasts have correct length."""
    logger.info("\n" + "="*70)
    logger.info("TESTING FORECAST LENGTH CORRECTNESS")
    logger.info("="*70)
    
    data = load_sample_data('CRWD')
    validator = WalkForwardValidator(
        initial_train_size=200,
        test_size=15,
        step_size=5,
        window_type='expanding'
    )
    
    # Test ARIMA forecast length
    train_data = data.iloc[:100]
    test_data = data.iloc[100:115]
    
    try:
        arima_forecast = validator._get_arima_forecast(train_data, test_data)
        assert len(arima_forecast) == len(test_data), f"ARIMA forecast length mismatch: {len(arima_forecast)} vs {len(test_data)}"
        assert not np.all(arima_forecast == arima_forecast[0]), "ARIMA forecast is constant (all same values)"
        logger.info(f"✓ ARIMA forecast length correct: {len(arima_forecast)}")
        
        # Test XGBoost forecast length
        xgb_forecast = validator._get_xgb_forecast(train_data, test_data, None)
        assert len(xgb_forecast) == len(test_data), f"XGBoost forecast length mismatch: {len(xgb_forecast)} vs {len(test_data)}"
        assert not np.all(xgb_forecast == xgb_forecast[0]), "XGBoost forecast is constant (all same values)"
        logger.info(f"✓ XGBoost forecast length correct: {len(xgb_forecast)}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Forecast length test failed: {e}")
        return False


def test_historical_results():
    """Test historical results loading and storage."""
    logger.info("\n" + "="*70)
    logger.info("TESTING HISTORICAL RESULTS STORAGE")
    logger.info("="*70)
    
    data = load_sample_data('CRWD')
    validator = WalkForwardValidator(
        initial_train_size=200,
        test_size=15,
        step_size=5,
        window_type='expanding'
    )
    
    try:
        # Run validation
        summary = validator.validate_ensemble(
            data=data,
            ticker='CRWD',
            ensemble=None,
            save_results=True
        )
        
        # Test loading historical results
        history = validator.load_historical_results(ticker='CRWD')
        assert len(history) > 0, "No historical results found"
        assert 'mean_mae' in history.columns, "Missing mean_mae column"
        assert 'mean_directional_accuracy' in history.columns, "Missing directional accuracy column"
        
        logger.info(f"✓ Historical results storage working")
        logger.info(f"  Historical runs: {len(history)}")
        logger.info(f"  Latest MAE: {history['mean_mae'].iloc[-1]:.2f}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Historical results test failed: {e}")
        return False


def test_multiple_tickers():
    """Test validation across multiple tickers."""
    logger.info("\n" + "="*70)
    logger.info("TESTING MULTIPLE TICKER VALIDATION")
    logger.info("="*70)
    
    # Update ticker list to match walk-foward-csv folder
    tickers = ['CLSK', 'CRWD', 'SOFI', 'DIS', 'SMR', 'TSM']
    data_sources = {}
    
    for ticker in tickers:
        data_sources[ticker] = load_sample_data(ticker)
    
    validator = WalkForwardValidator(
        initial_train_size=200,  # Changed from 60
        test_size=15,            # Changed from 8
        step_size=5,             # Same as original
        window_type='expanding'
    )
    
    try:
        # Run backtest across tickers
        comparison = validator.backtest_across_regimes(tickers, data_sources)
        
        assert len(comparison) > 0, "No comparison results"
        assert 'ticker' in comparison.columns, "Missing ticker column"
        assert 'mean_mae' in comparison.columns, "Missing mean_mae column"
        
        logger.info(f"✓ Multi-ticker validation working")
        logger.info(f"  Tickers tested: {len(comparison)}")
        logger.info(f"  Results:\n{comparison[['ticker', 'mean_mae', 'mean_directional_accuracy']].to_string(index=False)}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Multi-ticker test failed: {e}")
        return False


def test_visualization():
    """Test chart generation."""
    logger.info("\n" + "="*70)
    logger.info("TESTING VISUALIZATION GENERATION")
    logger.info("="*70)
    
    data = load_sample_data('CRWD')
    validator = WalkForwardValidator(
        initial_train_size=200,
        test_size=15,
        step_size=5,
        window_type='expanding'
    )
    
    try:
        # Run validation
        summary = validator.validate_ensemble(
            data=data,
            ticker='CRWD',
            ensemble=None,
            save_results=True
        )
        
        # Check if chart was created
        chart_files = list(validator.charts_path.glob("CRWD_*.png"))
        assert len(chart_files) > 0, "No chart files created"
        
        logger.info(f"✓ Visualization generation working")
        logger.info(f"  Chart files created: {len(chart_files)}")
        logger.info(f"  Latest chart: {chart_files[-1].name}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Visualization test failed: {e}")
        return False


def main():
    """Run all validation tests."""
    logger.info("Starting Walk-Forward Validation Tests")
    logger.info(f"Timestamp: {datetime.now().isoformat()}")
    
    tests = [
        ("Basic Validation", test_basic_validation),
        ("Forecast Lengths", test_forecast_lengths),
        ("Historical Results", test_historical_results),
        ("Multiple Tickers", test_multiple_tickers),
        ("Visualization", test_visualization)
    ]
    
    results = []
    
    for test_name, test_func in tests:
        logger.info(f"\nRunning test: {test_name}")
        try:
            success = test_func()
            results.append((test_name, success))
        except Exception as e:
            logger.error(f"Test {test_name} crashed: {e}")
            results.append((test_name, False))
    
    # Summary
    logger.info("\n" + "="*70)
    logger.info("TEST SUMMARY")
    logger.info("="*70)
    
    passed = sum(1 for _, success in results if success)
    total = len(results)
    
    for test_name, success in results:
        status = "✓ PASSED" if success else "❌ FAILED"
        logger.info(f"  {test_name}: {status}")
    
    logger.info(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        logger.info("🎉 All tests passed! Walk-forward validation is working correctly.")
    else:
        logger.warning(f"⚠️  {total - passed} tests failed. Please review the implementation.")
    
    return passed == total


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)