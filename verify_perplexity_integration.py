#!/usr/bin/env python3
"""
Perplexity Integration Verification Script

Tests all components of the Perplexity integration to ensure proper functionality.
"""
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

def test_imports():
    """Test that all required modules can be imported."""
    print("\n" + "="*60)
    print("TEST 1: Module Imports")
    print("="*60)
    
    try:
        from main_production_system.connectors.perplexity_connector import PerplexityConnector
        print("✅ PerplexityConnector import successful")
    except ImportError as e:
        print(f"❌ PerplexityConnector import failed: {e}")
        return False
    
    try:
        from main_production_system.dashboard.core.model_manager import (
            enrich_forecast_with_perplexity,
            predict_signal
        )
        print("✅ model_manager functions import successful")
    except ImportError as e:
        print(f"❌ model_manager import failed: {e}")
        return False
    
    return True


def test_enrichment():
    """Test forecast enrichment with Perplexity data."""
    print("\n" + "="*60)
    print("TEST 2: Forecast Enrichment")
    print("="*60)
    
    try:
        from main_production_system.dashboard.core.model_manager import enrich_forecast_with_perplexity
        
        # Mock forecast
        test_forecast = {
            'signal': 1,
            'confidence': 0.80,
            'model': 'TestModel',
            'timestamp': '2025-11-06'
        }
        
        # Enrich with test symbol
        enriched = enrich_forecast_with_perplexity(test_forecast, 'AAPL')
        
        # Check required fields
        required_fields = [
            'perplexity_sentiment',
            'perplexity_confidence',
            'perplexity_sentiment_score',
            'news_summary'
        ]
        
        missing_fields = [f for f in required_fields if f not in enriched]
        
        if missing_fields:
            print(f"❌ Missing fields: {missing_fields}")
            return False
        
        print("✅ All required fields present:")
        for field in required_fields:
            print(f"   - {field}: {enriched[field]}")
        
        return True
        
    except Exception as e:
        print(f"❌ Enrichment test failed: {e}")
        return False


def test_connector():
    """Test direct PerplexityConnector usage."""
    print("\n" + "="*60)
    print("TEST 3: PerplexityConnector Direct Test")
    print("="*60)
    
    try:
        from main_production_system.connectors.perplexity_connector import PerplexityConnector
        
        connector = PerplexityConnector()
        print("✅ Connector instantiated successfully")
        
        # Test get_market_sentiment
        result = connector.get_market_sentiment('AAPL')
        
        if 'sentiment' in result:
            print(f"✅ get_market_sentiment() returned: {result['sentiment']}")
        else:
            print("⚠️  get_market_sentiment() returned unexpected format")
        
        return True
        
    except Exception as e:
        print(f"❌ Connector test failed: {e}")
        print("   This may be due to missing API key or network issues")
        return False


def test_dashboard_integration():
    """Test dashboard components can load."""
    print("\n" + "="*60)
    print("TEST 4: Dashboard Integration")
    print("="*60)
    
    try:
        # Suppress streamlit warnings
        import warnings
        warnings.filterwarnings('ignore')
        
        from main_production_system.dashboard.pages.trading_page import render
        print("✅ trading_page module loaded")
        
        from main_production_system.dashboard.unified_dashboard import main
        print("✅ unified_dashboard module loaded")
        
        return True
        
    except Exception as e:
        print(f"❌ Dashboard integration test failed: {e}")
        return False


def check_requirements():
    """Check that required packages are installed."""
    print("\n" + "="*60)
    print("TEST 5: Required Packages")
    print("="*60)
    
    required_packages = [
        'aiohttp',
        'streamlit',
        'pandas',
        'numpy',
        'plotly'
    ]
    
    all_installed = True
    
    for package in required_packages:
        try:
            __import__(package)
            print(f"✅ {package} installed")
        except ImportError:
            print(f"❌ {package} NOT installed")
            all_installed = False
    
    return all_installed


def main():
    """Run all verification tests."""
    print("\n" + "🔍 " + "="*58 + " 🔍")
    print("   PERPLEXITY INTEGRATION VERIFICATION")
    print("🔍 " + "="*58 + " 🔍")
    
    results = {
        "Module Imports": test_imports(),
        "Forecast Enrichment": test_enrichment(),
        "Perplexity Connector": test_connector(),
        "Dashboard Integration": test_dashboard_integration(),
        "Required Packages": check_requirements()
    }
    
    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    
    for test_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status} - {test_name}")
    
    all_passed = all(results.values())
    
    print("\n" + "="*60)
    if all_passed:
        print("🎉 ALL TESTS PASSED - Integration is ready for use!")
    else:
        print("⚠️  SOME TESTS FAILED - Review errors above")
    print("="*60 + "\n")
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
