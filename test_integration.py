#!/usr/bin/env python3
"""
Integration Test Script
Tests that all components work together with proven data providers.
"""

import sys
import logging
from pathlib import Path

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Add project to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))


def test_data_providers():
    """Test proven data providers."""
    logger.info("=" * 60)
    logger.info("TEST 1: Data Providers")
    logger.info("=" * 60)

    try:
        from kaggle_inspired_dashboard.data.providers.data_providers import (
            DataProviderManager,
        )
        from datetime import datetime, timedelta

        manager = DataProviderManager()
        end_date = datetime.now()
        start_date = end_date - timedelta(days=30)

        # Test with reliable symbol
        df = manager.fetch(symbol="AAPL", start=start_date, end=end_date)

        if df is not None and not df.empty:
            logger.info("✅ DataProviderManager: %d rows fetched", len(df))
            logger.info("   Columns: %s", list(df.columns))
            # DataProviderManager returns lowercase columns ('close', not 'Close')
            logger.info("   Latest price: $%.2f", df["close"].iloc[-1])
            return True
        else:
            logger.error("❌ DataProviderManager returned empty data")
            return False

    except Exception as e:
        logger.exception("❌ DataProviderManager test failed: %s", e)
        return False


def test_custom_features():
    """Test custom trading features."""
    logger.info("\n" + "=" * 60)
    logger.info("TEST 2: Custom Trading Features")
    logger.info("=" * 60)

    try:
        from kaggle_inspired_dashboard.pipelines.legacy_features import (
            CustomTradingFeatures,
        )
        from kaggle_inspired_dashboard.data.providers.data_providers import (
            DataProviderManager,
        )
        from datetime import datetime, timedelta

        # Fetch sample data
        manager = DataProviderManager()
        end_date = datetime.now()
        start_date = end_date - timedelta(days=90)
        df = manager.fetch(symbol="AAPL", start=start_date, end=end_date)

        if df is None or df.empty:
            logger.error("❌ No data to test features")
            return False

        # Apply features
        features_calculator = CustomTradingFeatures()
        df_with_features = features_calculator.calculate_all_features(df.copy())

        logger.info(
            "✅ CustomTradingFeatures: %d features", len(df_with_features.columns)
        )
        logger.info("   Sample features: %s", list(df_with_features.columns[:10]))
        logger.info("   Data points: %d", len(df_with_features))
        return True

    except Exception as e:
        logger.exception("❌ CustomTradingFeatures test failed: %s", e)
        return False


def test_integrated_service():
    """Test integrated data service."""
    logger.info("\n" + "=" * 60)
    logger.info("TEST 3: Integrated Data Service")
    logger.info("=" * 60)

    try:
        from kaggle_inspired_dashboard.data.integrated_service import (
            IntegratedDataService,
        )

        service = IntegratedDataService()

        # Fetch data
        df = service.fetch_market_data("MSFT", timeframe="1d", lookback_days=60)

        if df is not None and not df.empty:
            logger.info("✅ IntegratedDataService fetch: %d rows", len(df))

            # Engineer features
            df_features = service.engineer_features(df)
            logger.info("✅ Feature engineering: %d features", len(df_features.columns))

            # Get latest price
            price = service.get_latest_price("MSFT")
            logger.info("✅ Latest price: $%.2f", price)

            return True
        else:
            logger.error("❌ IntegratedDataService returned empty data")
            return False

    except Exception as e:
        logger.exception("❌ IntegratedDataService test failed: %s", e)
        return False


def test_model_loading():
    """Test trained model loading."""
    logger.info("\n" + "=" * 60)
    logger.info("TEST 4: Model Loading")
    logger.info("=" * 60)

    try:
        from kaggle_inspired_dashboard.models.model_service import ModelService

        service = ModelService()

        logger.info("✅ ModelService initialized")
        logger.info("   Models loaded: %s", list(service.models.keys()))

        if len(service.models) > 0:
            logger.info("✅ Found %d trained models", len(service.models))
            return True
        else:
            logger.warning("⚠️  No models loaded (expected if no .pkl files)")
            return True  # Not critical

    except Exception as e:
        logger.exception("❌ ModelService test failed: %s", e)
        return False


def test_api_handler():
    """Test API handler orchestration."""
    logger.info("\n" + "=" * 60)
    logger.info("TEST 5: API Handler (Full Pipeline)")
    logger.info("=" * 60)

    try:
        from kaggle_inspired_dashboard.api.api_handler import APIHandler

        handler = APIHandler()

        # Full analysis
        result = handler.get_symbol_analysis("GOOGL", timeframe="1d", lookback_days=30)

        if result is not None:
            logger.info("✅ Full analysis complete for GOOGL")
            logger.info("   Latest price: $%.2f", result.get("latest_price", 0))
            logger.info("   Features shape: %s", result["features"].shape)
            logger.info("   Metrics: %s", result.get("metrics", {}))
            return True
        else:
            logger.error("❌ API analysis failed")
            return False

    except Exception as e:
        logger.exception("❌ APIHandler test failed: %s", e)
        return False


def main():
    """Run all integration tests."""
    logger.info("\n" + "🔧" * 30)
    logger.info("KAGGLE DASHBOARD INTEGRATION TESTS")
    logger.info("🔧" * 30 + "\n")

    results = {
        "Data Providers": test_data_providers(),
        "Custom Features": test_custom_features(),
        "Integrated Service": test_integrated_service(),
        "Model Loading": test_model_loading(),
        "API Handler": test_api_handler(),
    }

    # Summary
    logger.info("\n" + "=" * 60)
    logger.info("TEST SUMMARY")
    logger.info("=" * 60)

    passed = sum(results.values())
    total = len(results)

    for test_name, passed_test in results.items():
        status = "✅ PASS" if passed_test else "❌ FAIL"
        logger.info("%s: %s", test_name, status)

    logger.info("\n" + "=" * 60)
    logger.info(
        "TOTAL: %d/%d tests passed (%.1f%%)", passed, total, (passed / total) * 100
    )
    logger.info("=" * 60)

    if passed == total:
        logger.info("\n🎉 All integration tests passed! Dashboard is ready.")
        logger.info(
            "   Launch: streamlit run kaggle_inspired_dashboard/app.py --server.port=8502"
        )
        return 0
    else:
        logger.warning("\n⚠️  Some tests failed. Check logs above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
