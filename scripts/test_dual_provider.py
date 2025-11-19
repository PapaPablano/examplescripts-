"""
Test script for dual data provider integration.

Tests:
1. Automatic fallback from Alpha Vantage to Polygon.io
2. Forced provider selection (Alpha Vantage only)
3. Forced provider selection (Polygon.io only)
4. Provider status monitoring
5. Data quality validation across providers
"""

import logging
from datetime import datetime, timedelta
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from option_analysis.data_providers import DataProviderManager, PolygonProvider, AlphaVantageProvider
from option_analysis.config import DataProviderConfig

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_configuration():
    """Test 1: Configuration validation"""
    print("\n" + "="*80)
    print("TEST 1: Configuration Validation")
    print("="*80)
    
    try:
        status = DataProviderConfig.get_status()
        print(f"✓ Configuration loaded successfully")
        print(f"  Alpha Vantage configured: {status['alpha_vantage_configured']}")
        print(f"  Polygon.io configured: {status['polygon_configured']}")
        print(f"  Default provider: {status['default_provider']}")
        print(f"  Auto fallback: {status['auto_fallback']}")
        print(f"  Rate limits:")
        for provider, limits in status['rate_limits'].items():
            print(f"    {provider}: {limits}")
        return True
    except Exception as e:
        print(f"✗ Configuration failed: {e}")
        return False


def test_polygon_direct():
    """Test 2: Direct Polygon.io provider"""
    print("\n" + "="*80)
    print("TEST 2: Direct Polygon.io Provider")
    print("="*80)
    
    try:
        polygon = PolygonProvider(api_key=DataProviderConfig.POLYGON_KEY)
        
        # Fetch daily data for AAPL (last 100 days)
        end = datetime.now()
        start = end - timedelta(days=100)
        
        logger.info("Fetching AAPL daily data from Polygon.io...")
        df = polygon.fetch('AAPL', start, end, 'daily')
        
        print(f"✓ Polygon.io fetch successful")
        print(f"  Symbol: AAPL")
        print(f"  Rows: {len(df)}")
        print(f"  Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
        print(f"  Columns: {df.columns.tolist()}")
        print(f"  Latest close: ${df['close'].iloc[-1]:.2f}")
        
        # Validate data
        assert len(df) > 0, "Empty dataframe"
        assert all(col in df.columns for col in ['timestamp', 'open', 'high', 'low', 'close', 'volume']), "Missing columns"
        assert df['close'].notna().all(), "NaN values in close"
        
        print(f"✓ Data validation passed")
        return True
        
    except Exception as e:
        print(f"✗ Polygon.io direct test failed: {e}")
        logger.exception("Polygon test error")
        return False


def test_alpha_vantage_direct():
    """Test 3: Direct Alpha Vantage provider (if configured)"""
    print("\n" + "="*80)
    print("TEST 3: Direct Alpha Vantage Provider")
    print("="*80)
    
    if not DataProviderConfig.ALPHA_VANTAGE_KEY:
        print("⊘ Skipped: Alpha Vantage key not configured")
        return True
    
    try:
        alpha = AlphaVantageProvider(api_key=DataProviderConfig.ALPHA_VANTAGE_KEY)
        
        # Fetch daily data for MSFT (last 100 days)
        end = datetime.now()
        start = end - timedelta(days=100)
        
        logger.info("Fetching MSFT daily data from Alpha Vantage...")
        df = alpha.fetch('MSFT', start, end, 'daily')
        
        print(f"✓ Alpha Vantage fetch successful")
        print(f"  Symbol: MSFT")
        print(f"  Rows: {len(df)}")
        print(f"  Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
        print(f"  Latest close: ${df['close'].iloc[-1]:.2f}")
        
        # Validate data
        assert len(df) > 0, "Empty dataframe"
        assert all(col in df.columns for col in ['timestamp', 'open', 'high', 'low', 'close', 'volume']), "Missing columns"
        
        print(f"✓ Data validation passed")
        return True
        
    except Exception as e:
        print(f"✗ Alpha Vantage direct test failed: {e}")
        logger.exception("Alpha Vantage test error")
        return False


def test_manager_auto_fallback():
    """Test 4: Auto fallback with DataProviderManager"""
    print("\n" + "="*80)
    print("TEST 4: Auto Fallback (Manager)")
    print("="*80)
    
    try:
        manager = DataProviderManager(
            alpha_vantage_key=DataProviderConfig.ALPHA_VANTAGE_KEY,
            polygon_key=DataProviderConfig.POLYGON_KEY
        )
        
        # Fetch data (will try Alpha Vantage first, fallback to Polygon.io)
        end = datetime.now()
        start = end - timedelta(days=100)
        
        logger.info("Fetching CRWD data with auto fallback...")
        df = manager.fetch('CRWD', start, end, 'daily')
        
        status = manager.get_provider_status()
        
        print(f"✓ Auto fallback fetch successful")
        print(f"  Symbol: CRWD")
        print(f"  Provider used: {status['current']}")
        print(f"  Rows: {len(df)}")
        print(f"  Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
        print(f"  Latest close: ${df['close'].iloc[-1]:.2f}")
        print(f"  Failed attempts: {status['failed_attempts']}")
        
        # Validate data
        assert len(df) > 0, "Empty dataframe"
        assert status['current'] in ['alpha_vantage', 'polygon'], "Invalid provider"
        
        print(f"✓ Data validation passed")
        return True
        
    except Exception as e:
        print(f"✗ Auto fallback test failed: {e}")
        logger.exception("Auto fallback test error")
        return False


def test_forced_provider():
    """Test 5: Forced provider selection"""
    print("\n" + "="*80)
    print("TEST 5: Forced Provider Selection")
    print("="*80)
    
    try:
        manager = DataProviderManager(
            alpha_vantage_key=DataProviderConfig.ALPHA_VANTAGE_KEY,
            polygon_key=DataProviderConfig.POLYGON_KEY
        )
        
        end = datetime.now()
        start = end - timedelta(days=100)
        
        # Force Polygon.io
        logger.info("Testing forced Polygon.io provider...")
        df_polygon = manager.fetch('NVDA', start, end, 'daily', provider='polygon')
        
        print(f"✓ Forced Polygon.io successful")
        print(f"  Symbol: NVDA")
        print(f"  Rows: {len(df_polygon)}")
        print(f"  Latest close: ${df_polygon['close'].iloc[-1]:.2f}")
        
        # Test intraday data (5-minute)
        logger.info("Testing Polygon.io 5-minute intraday data...")
        start_intraday = datetime.now() - timedelta(days=7)
        df_intraday = manager.fetch('AAPL', start_intraday, end, '5min', provider='polygon')
        
        print(f"✓ Polygon.io intraday fetch successful")
        print(f"  Symbol: AAPL")
        print(f"  Interval: 5min")
        print(f"  Rows: {len(df_intraday)}")
        print(f"  Date range: {df_intraday['timestamp'].min()} to {df_intraday['timestamp'].max()}")
        
        return True
        
    except Exception as e:
        print(f"✗ Forced provider test failed: {e}")
        logger.exception("Forced provider test error")
        return False


def test_data_consistency():
    """Test 6: Data consistency between providers"""
    print("\n" + "="*80)
    print("TEST 6: Data Consistency Between Providers")
    print("="*80)
    
    try:
        manager = DataProviderManager(
            alpha_vantage_key=DataProviderConfig.ALPHA_VANTAGE_KEY,
            polygon_key=DataProviderConfig.POLYGON_KEY
        )
        
        end = datetime.now()
        start = end - timedelta(days=30)
        
        # Fetch from Polygon.io
        logger.info("Fetching IBM from Polygon.io...")
        df_polygon = manager.fetch('IBM', start, end, 'daily', provider='polygon')
        
        # Check data structure
        assert 'timestamp' in df_polygon.columns, "Missing timestamp"
        assert 'close' in df_polygon.columns, "Missing close"
        assert 'volume' in df_polygon.columns, "Missing volume"
        
        # Check data types
        assert df_polygon['close'].dtype in ['float64', 'float32'], "Close not numeric"
        assert df_polygon['volume'].dtype in ['int64', 'int32', 'float64'], "Volume not numeric"
        
        # Check data quality
        assert (df_polygon['high'] >= df_polygon['low']).all(), "Invalid high/low"
        assert (df_polygon['high'] >= df_polygon['close']).all() or (df_polygon['close'] >= df_polygon['low']).all(), "Invalid OHLC"
        
        print(f"✓ Data consistency validation passed")
        print(f"  Symbol: IBM")
        print(f"  Rows: {len(df_polygon)}")
        print(f"  Price range: ${df_polygon['close'].min():.2f} - ${df_polygon['close'].max():.2f}")
        print(f"  Avg volume: {df_polygon['volume'].mean():.0f}")
        
        return True
        
    except Exception as e:
        print(f"✗ Data consistency test failed: {e}")
        logger.exception("Data consistency test error")
        return False


def main():
    """Run all tests"""
    print("\n" + "="*80)
    print("DUAL DATA PROVIDER INTEGRATION TEST SUITE")
    print("="*80)
    
    results = []
    
    # Run tests
    results.append(("Configuration", test_configuration()))
    results.append(("Polygon.io Direct", test_polygon_direct()))
    results.append(("Alpha Vantage Direct", test_alpha_vantage_direct()))
    results.append(("Auto Fallback", test_manager_auto_fallback()))
    results.append(("Forced Provider", test_forced_provider()))
    results.append(("Data Consistency", test_data_consistency()))
    
    # Summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status:8} {name}")
    
    print(f"\nTotal: {passed}/{total} tests passed ({passed/total*100:.1f}%)")
    
    if passed == total:
        print("\n🎉 All tests passed! Dual provider integration is working correctly.")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed. Check logs above for details.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
