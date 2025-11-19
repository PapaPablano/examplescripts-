"""
Test script for new provider priority order: Polygon → Alpha Vantage → Yahoo Finance

Tests:
1. Yahoo Finance direct (no API key required)
2. Auto fallback with all 3 providers
3. Configuration validation
"""

import logging
from datetime import datetime, timedelta
from src.option_analysis.data_providers import (
    YahooFinanceProvider,
    DataProviderManager
)
from src.option_analysis.config import DataProviderConfig

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_yahoo_finance_direct():
    """Test Yahoo Finance provider directly (no API key needed!)"""
    print("\n" + "="*80)
    print("TEST 1: Yahoo Finance Direct (FREE - No API Key Required!)")
    print("="*80)
    
    try:
        provider = YahooFinanceProvider()
        
        # Test daily data
        end = datetime.now()
        start = end - timedelta(days=90)
        
        logger.info(f"Fetching TSLA daily data from Yahoo Finance...")
        df = provider.fetch('TSLA', start, end, 'daily')
        
        print(f"✓ Yahoo Finance fetch successful")
        print(f"  Symbol: TSLA")
        print(f"  Rows: {len(df)}")
        print(f"  Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
        print(f"  Columns: {df.columns.tolist()}")
        print(f"  Latest close: ${df.iloc[-1]['close']:.2f}")
        
        return True
        
    except Exception as e:
        print(f"✗ Yahoo Finance test failed: {e}")
        logger.error(f"Yahoo Finance test error", exc_info=True)
        return False


def test_manager_priority():
    """Test DataProviderManager with new priority: Polygon → Alpha Vantage → Yahoo Finance"""
    print("\n" + "="*80)
    print("TEST 2: Auto Fallback Priority (Polygon → Alpha Vantage → Yahoo Finance)")
    print("="*80)
    
    try:
        # Initialize manager (will try all 3 providers)
        manager = DataProviderManager()
        
        print(f"✓ DataProviderManager initialized")
        print(f"  Available providers: {list(manager.providers.keys())}")
        print(f"  Current provider: {manager.current_provider}")
        
        # Test fetch with auto-fallback
        end = datetime.now()
        start = end - timedelta(days=60)
        
        logger.info(f"Fetching META data with auto fallback...")
        df = manager.fetch('META', start, end, 'daily')
        
        print(f"✓ Auto fallback fetch successful")
        print(f"  Symbol: META")
        print(f"  Provider used: {manager.current_provider}")
        print(f"  Rows: {len(df)}")
        print(f"  Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
        print(f"  Latest close: ${df.iloc[-1]['close']:.2f}")
        print(f"  Failed attempts: {manager.failed_attempts}")
        
        return True
        
    except Exception as e:
        print(f"✗ Auto fallback test failed: {e}")
        logger.error(f"Auto fallback test error", exc_info=True)
        return False


def test_configuration():
    """Test configuration validation"""
    print("\n" + "="*80)
    print("TEST 3: Configuration Validation")
    print("="*80)
    
    try:
        # Validate config
        DataProviderConfig.validate()
        
        print(f"✓ Configuration loaded successfully")
        
        # Get status
        status = DataProviderConfig.get_status()
        
        print(f"  Polygon.io configured: {status['polygon_configured']}")
        print(f"  Alpha Vantage configured: {status['alpha_vantage_configured']}")
        print(f"  Yahoo Finance configured: {status['yahoo_finance_configured']}")
        print(f"  Default provider: {status['default_provider']}")
        print(f"  Auto fallback: {status['auto_fallback']}")
        print(f"  Rate limits:")
        for provider, limit in status['rate_limits'].items():
            print(f"    {provider}: {limit}")
        
        return True
        
    except Exception as e:
        print(f"✗ Configuration test failed: {e}")
        logger.error(f"Configuration test error", exc_info=True)
        return False


def main():
    """Run all tests"""
    print("="*80)
    print("PROVIDER PRIORITY TEST SUITE")
    print("NEW ORDER: Polygon.io → Alpha Vantage → Yahoo Finance")
    print("="*80)
    
    results = []
    
    # Test 1: Configuration
    results.append(("Configuration", test_configuration()))
    
    # Test 2: Yahoo Finance Direct
    results.append(("Yahoo Finance Direct", test_yahoo_finance_direct()))
    
    # Test 3: Auto Fallback
    results.append(("Auto Fallback Priority", test_manager_priority()))
    
    # Summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"{status:8} {name}")
    
    passed_count = sum(1 for _, p in results if p)
    total_count = len(results)
    percentage = (passed_count / total_count * 100) if total_count > 0 else 0
    
    print(f"\nTotal: {passed_count}/{total_count} tests passed ({percentage:.1f}%)")
    
    if passed_count < total_count:
        print("\n⚠️  Some tests failed. Check logs above for details.")
        exit(1)
    else:
        print("\n🎉 All tests passed!")
        exit(0)


if __name__ == "__main__":
    main()
