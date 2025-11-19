#!/usr/bin/env python3
"""
Integrated Data Service - Uses proven data providers from original dashboard
"""

import logging
import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import pandas as pd

# Add project root to path for imports
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from kaggle_inspired_dashboard.data.providers.data_providers import (
    DataProviderManager,
    PolygonProvider,
    YahooFinanceProvider,
)
from kaggle_inspired_dashboard.pipelines.legacy_features import CustomTradingFeatures
from ..config import config

logger = logging.getLogger(__name__)


class IntegratedDataService:
    """
    Enhanced data service using proven components from original dashboard.
    Integrates: DataProviderManager + CustomTradingFeatures
    """

    def __init__(self):
        """Initialize with proven data providers and feature engineers."""
        self.config = config.data if config.data else None
        self.cache: Dict[str, pd.DataFrame] = {}
        self.last_fetch: Dict[str, datetime] = {}
        # Safe defaults if config not initialized
        self._refresh_interval = self.config.refresh_interval if self.config else 300
        self._max_symbols = self.config.max_symbols_batch if self.config else 10

        # Initialize data provider manager
        self.provider_manager = DataProviderManager()

        # Initialize feature engineer (your proven implementation)
        self.feature_engineer = CustomTradingFeatures()

        logger.info(
            "IntegratedDataService initialized with DataProviderManager + CustomTradingFeatures"
        )

    def fetch_market_data(
        self, symbol: str, timeframe: str = "1d", lookback_days: int = 365
    ) -> Optional[pd.DataFrame]:
        """
        Fetch market data using proven DataProviderManager.

        Args:
            symbol: Stock symbol
            timeframe: Data resolution
            lookback_days: Historical window

        Returns:
            DataFrame with OHLCV data
        """
        cache_key = f"{symbol}_{timeframe}_{lookback_days}"

        # Check cache
        if self._is_cache_valid(cache_key):
            logger.info("Cache hit for %s", cache_key)
            return self.cache[cache_key]

        # Calculate date range
        end_date = datetime.now()
        start_date = end_date - timedelta(days=lookback_days)

        try:
            # Use proven DataProviderManager with automatic fallback
            # Note: DataProviderManager doesn't use timeframe parameter, always returns daily data
            df = self.provider_manager.fetch(
                symbol=symbol, start=start_date, end=end_date
            )

            if df is not None and not df.empty:
                df = self._standardize_dataframe(df)
                self.cache[cache_key] = df
                self.last_fetch[cache_key] = datetime.now()
                logger.info(
                    "Fetched %d rows for %s via DataProviderManager", len(df), symbol
                )
                return df

        except Exception as e:
            logger.exception("DataProviderManager fetch failed for %s: %s", symbol, e)

        logger.error("All data sources failed for %s", symbol)
        return None

    def _standardize_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Standardize DataFrame schema."""
        # Rename columns to lowercase if needed
        column_mapping = {
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
            "Adj Close": "adj_close",
        }
        df = df.rename(columns=column_mapping)

        # Ensure datetime index
        if not isinstance(df.index, pd.DatetimeIndex):
            if "Date" in df.columns:
                df["Date"] = pd.to_datetime(df["Date"], utc=True)
                df = df.set_index("Date")
            elif "date" in df.columns:
                df["date"] = pd.to_datetime(df["date"], utc=True)
                df = df.set_index("date")

        # Sort and deduplicate
        df = df.sort_index()
        df = df[~df.index.duplicated(keep="last")]

        return df

    def _is_cache_valid(self, cache_key: str) -> bool:
        """Check if cached data is still valid."""
        if cache_key not in self.cache:
            return False
        last_fetch = self.last_fetch.get(cache_key)
        if last_fetch is None:
            return False
        age_seconds = (datetime.now() - last_fetch).total_seconds()
        return age_seconds < self._refresh_interval

    def engineer_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Generate features using CustomTradingFeatures (your proven implementation).

        Args:
            df: Raw OHLCV DataFrame

        Returns:
            DataFrame with engineered features
        """
        if df is None or df.empty:
            return df

        try:
            # Use your proven CustomTradingFeatures
            df_with_features = self.feature_engineer.calculate_all_features(df.copy())
            logger.info(
                "CustomTradingFeatures: %d features for %d rows",
                len(df_with_features.columns),
                len(df_with_features),
            )
            return df_with_features

        except Exception as e:
            logger.exception("Feature engineering failed: %s", e)
            return df

    def batch_fetch(self, symbols: List[str], **kwargs) -> Dict[str, pd.DataFrame]:
        """
        Fetch data for multiple symbols.

        Args:
            symbols: List of stock symbols
            **kwargs: Additional arguments

        Returns:
            Dict mapping symbols to DataFrames
        """
        results = {}
        max_symbols = min(len(symbols), self._max_symbols)

        for symbol in symbols[:max_symbols]:
            df = self.fetch_market_data(symbol, **kwargs)
            if df is not None:
                results[symbol] = df

        logger.info("Batch fetched %d/%d symbols", len(results), len(symbols))
        return results

    def get_latest_price(self, symbol: str) -> Optional[float]:
        """Get most recent price."""
        df = self.fetch_market_data(symbol, lookback_days=5)
        if df is not None and not df.empty:
            return float(df["close"].iloc[-1])
        return None

    def clear_cache(self, symbol: Optional[str] = None) -> None:
        """Clear cache."""
        if symbol:
            keys_to_delete = [k for k in self.cache.keys() if k.startswith(symbol)]
            for key in keys_to_delete:
                del self.cache[key]
                del self.last_fetch[key]
            logger.info("Cleared cache for %s", symbol)
        else:
            self.cache.clear()
            self.last_fetch.clear()
            logger.info("Cleared all cache")
