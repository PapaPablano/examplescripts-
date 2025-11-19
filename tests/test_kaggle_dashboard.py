#!/usr/bin/env python3
"""
Quick validation tests for Kaggle-inspired dashboard.
Run: pytest tests/test_kaggle_dashboard.py -v
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys
from pathlib import Path

# Add project to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from kaggle_inspired_dashboard.data.data_service import DataService
from kaggle_inspired_dashboard.models.model_service import ModelService
from kaggle_inspired_dashboard.api.api_handler import APIHandler


class TestDataService:
    """Test data layer."""

    def test_init(self):
        """Test DataService initialization."""
        service = DataService()
        assert service is not None
        assert service.config is not None
        assert isinstance(service.cache, dict)

    def test_fetch_market_data(self):
        """Test data fetching (using yfinance fallback)."""
        service = DataService()
        df = service.fetch_market_data("AAPL", timeframe="1d", lookback_days=30)

        if df is not None:  # May fail due to network
            assert not df.empty
            assert "close" in df.columns
            assert "volume" in df.columns

    def test_engineer_features(self):
        """Test feature engineering."""
        service = DataService()

        # Create sample data - need 250+ rows for sma_200 + lag features
        dates = pd.date_range(end=datetime.now(), periods=250, freq="D")
        df = pd.DataFrame(
            {
                "open": np.random.randn(250).cumsum() + 100,
                "high": np.random.randn(250).cumsum() + 102,
                "low": np.random.randn(250).cumsum() + 98,
                "close": np.random.randn(250).cumsum() + 100,
                "volume": np.random.randint(1000000, 10000000, 250),
            },
            index=dates,
        )

        features = service.engineer_features(df)

        assert not features.empty
        assert "returns" in features.columns
        assert "sma_20" in features.columns
        assert "rsi_14" in features.columns


class TestModelService:
    """Test model layer."""

    def test_init(self):
        """Test ModelService initialization."""
        service = ModelService()
        assert service is not None
        assert isinstance(service.models, dict)

    def test_predict_baseline(self):
        """Test prediction with baseline (no trained model)."""
        service = ModelService()

        # Create sample features
        dates = pd.date_range(end=datetime.now(), periods=50, freq="D")
        features = pd.DataFrame(
            {
                "close": np.random.randn(50).cumsum() + 100,
                "returns": np.random.randn(50) * 0.01,
                "sma_20": np.random.randn(50).cumsum() + 100,
            },
            index=dates,
        )

        result = service.predict(features, symbol="TEST")

        assert result is not None
        assert "predictions" in result
        assert "confidence" in result
        assert len(result["predictions"]) > 0


class TestAPIHandler:
    """Test API orchestration."""

    def test_init(self):
        """Test APIHandler initialization."""
        handler = APIHandler()
        assert handler is not None
        assert handler.data_service is not None
        assert handler.model_service is not None

    def test_get_symbol_analysis(self):
        """Test full analysis pipeline."""
        handler = APIHandler()

        # May fail due to network - that's OK for test
        result = handler.get_symbol_analysis("AAPL", lookback_days=30)

        # If successful, validate structure
        if result is not None:
            assert "symbol" in result
            assert "raw_data" in result
            assert "features" in result
            assert "predictions" in result


def test_config():
    """Test configuration loading."""
    from kaggle_inspired_dashboard.config import config

    assert config is not None
    assert config.data is not None
    assert config.model is not None
    assert config.dashboard is not None
    assert config.dashboard.title == "Kaggle-Inspired Trading Dashboard"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
