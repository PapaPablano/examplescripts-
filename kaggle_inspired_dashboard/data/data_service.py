#!/usr/bin/env python3
"""
Data Service - Data Layer Component
Real-time ingestion, preprocessing, and feature engineering pipeline.
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import pandas as pd
import numpy as np
from .feature_engineering import FeatureEngineer

from ..config import config

logger = logging.getLogger(__name__)


class DataService:
    """
    Handles all data operations: ingestion, cleaning, feature engineering.
    Implements fallback chain for reliable data sourcing.
    """

    def __init__(self):
        """Initialize data service with configured providers."""
        # Config may not always have a populated 'data' attribute; apply defensive defaults
        self.config = getattr(config, "data", None)
        self._defaults = {
            "primary_provider": "yfinance",
            "fallback_providers": [],
            "refresh_interval": 3600,
            "max_symbols_batch": 10,
        }
        self.cache: Dict[str, pd.DataFrame] = {}
        self.last_fetch: Dict[str, datetime] = {}
        logger.info(
            "DataService initialized with %s provider", self._cfg("primary_provider")
        )

    def _cfg(self, key: str):
        """Safe config attribute access with defaults."""
        if self.config is None:
            return self._defaults[key]
        return getattr(self.config, key, self._defaults[key])

    def fetch_market_data(
        self, symbol: str, timeframe: str = "1d", lookback_days: int = 365
    ) -> Optional[pd.DataFrame]:
        """
        Fetch market data with fallback chain.

        Args:
            symbol: Stock symbol (e.g., 'AAPL')
            timeframe: Data resolution ('1d', '4h', '1h')
            lookback_days: Historical data window

        Returns:
            DataFrame with OHLCV data or None if all sources fail
        """
        cache_key = f"{symbol}_{timeframe}_{lookback_days}"

        # Check cache validity
        if self._is_cache_valid(cache_key):
            logger.info("Cache hit for %s", cache_key)
            return self.cache[cache_key]

        # Try primary provider
        df = self._fetch_from_provider(
            symbol, timeframe, lookback_days, self._cfg("primary_provider")
        )

        # Fallback chain
        if df is None or df.empty:
            for provider in self._cfg("fallback_providers"):
                logger.warning("Primary failed, trying fallback: %s", provider)
                df = self._fetch_from_provider(
                    symbol, timeframe, lookback_days, provider
                )
                if df is not None and not df.empty:
                    break

        if df is not None and not df.empty:
            df = self._standardize_dataframe(df)
            self.cache[cache_key] = df
            self.last_fetch[cache_key] = datetime.now()
            logger.info("Fetched %d rows for %s", len(df), symbol)
            return df

        logger.error("All data sources failed for %s", symbol)
        return None

    def _fetch_from_provider(
        self, symbol: str, timeframe: str, lookback_days: int, provider: str
    ) -> Optional[pd.DataFrame]:
        """
        Fetch from specific provider (stub for now - implement provider logic).

        Args:
            symbol: Stock symbol
            timeframe: Data resolution
            lookback_days: Historical window
            provider: Provider name ('polygon', 'alpha_vantage', 'yfinance')

        Returns:
            Raw DataFrame or None
        """
        try:
            if provider == "yfinance":
                import yfinance as yf

                ticker = yf.Ticker(symbol)
                end_date = datetime.now()
                start_date = end_date - timedelta(days=lookback_days)
                df = ticker.history(start=start_date, end=end_date, interval=timeframe)
                return df if not df.empty else None

            elif provider == "polygon":
                # TODO: Implement Polygon API call
                logger.info("Polygon provider not yet implemented, using yfinance")
                return self._fetch_from_provider(
                    symbol, timeframe, lookback_days, "yfinance"
                )

            elif provider == "alpha_vantage":
                # TODO: Implement Alpha Vantage API call
                logger.info("Alpha Vantage not yet implemented")
                return None

        except Exception as e:
            logger.exception("Provider %s failed for %s: %s", provider, symbol, e)
            return None

    def _standardize_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Standardize DataFrame schema across providers.

        Args:
            df: Raw DataFrame from provider

        Returns:
            Standardized DataFrame with consistent columns
        """
        # Rename columns to standard format
        column_mapping = {
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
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

        # Sort by date
        df = df.sort_index()

        # Remove duplicates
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
        return age_seconds < self._cfg("refresh_interval")

    def engineer_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Generate technical indicators and features.

        Args:
            df: Standardized OHLCV DataFrame

        Returns:
            DataFrame with engineered features
        """
        if df is None or df.empty:
            return df

        df = df.copy()
        n_rows = len(df)

        # Price-based features
        df["returns"] = df["close"].pct_change()
        df["log_returns"] = np.log(df["close"] / df["close"].shift(1))

        # Adaptive moving average windows based on available data
        # Use smaller windows if not enough data
        ma_windows = [20, 50]
        if n_rows >= 200:
            ma_windows.append(200)
        elif n_rows >= 100:
            ma_windows.append(100)

        for window in ma_windows:
            if n_rows >= window:
                df[f"sma_{window}"] = df["close"].rolling(window=window).mean()
                df[f"ema_{window}"] = df["close"].ewm(span=window, adjust=False).mean()

        # Volatility
        df["volatility_20"] = df["returns"].rolling(window=20).std()

        # Volume features
        df["volume_sma_20"] = df["volume"].rolling(window=20).mean()
        df["volume_ratio"] = df["volume"] / df["volume_sma_20"]

        # Momentum indicators
        df["rsi_14"] = self._calculate_rsi(df["close"], period=14)
        df["macd"], df["macd_signal"] = self._calculate_macd(df["close"])

        # Price position
        df["price_pct_sma_20"] = (df["close"] - df["sma_20"]) / df["sma_20"]
        if "sma_50" in df.columns:
            df["price_pct_sma_50"] = (df["close"] - df["sma_50"]) / df["sma_50"]

        # Lag features
        for lag in [1, 2, 3, 5, 10]:
            df[f"close_lag_{lag}"] = df["close"].shift(lag)
            df[f"returns_lag_{lag}"] = df["returns"].shift(lag)

        # Drop NaN rows from feature engineering - but be less aggressive
        # Only drop rows where critical features are NaN
        critical_cols = ["close", "returns", "sma_20", "ema_20"]
        df = df.dropna(subset=[c for c in critical_cols if c in df.columns])

        logger.info("Engineered %d features for %d rows", len(df.columns), len(df))
        return df

    def fetch_and_process(
        self,
        symbol: str,
        timeframe: str = "1d",
        lookback_days: int = 365,
        advanced: bool = True,
    ) -> Optional[pd.DataFrame]:
        """Unified fetch + feature engineering pipeline.

        Args:
            symbol: Ticker symbol.
            timeframe: Resolution string (e.g. '1d').
            lookback_days: Historical window length.
            advanced: If True, apply full FeatureEngineer advanced set.

        Returns:
            DataFrame with engineered features or None.
        """
        raw_df = self.fetch_market_data(
            symbol, timeframe=timeframe, lookback_days=lookback_days
        )
        if raw_df is None or raw_df.empty:
            logger.warning("No raw data returned for %s", symbol)
            return None

        # Basic / legacy features
        base_features = self.engineer_features(raw_df)

        if not advanced:
            return base_features

        # Prepare DataFrame for advanced feature engineering (expects capitalized OHLCV)
        advanced_df = raw_df.copy()
        rename_back = {
            "open": "Open",
            "high": "High",
            "low": "Low",
            "close": "Close",
            "volume": "Volume",
        }
        # If already capitalized (provider direct), this is a no-op for existing columns
        for lower, upper in rename_back.items():
            if lower in advanced_df.columns and upper not in advanced_df.columns:
                advanced_df[upper] = advanced_df[lower]

        fe = FeatureEngineer()
        try:
            engineered_adv = fe.engineer_all_features(
                advanced_df[["Open", "High", "Low", "Close", "Volume"]]
            )
        except Exception as e:
            logger.exception("Advanced feature engineering failed: %s", e)
            return base_features

        # Merge base and advanced (align on index)
        # Avoid duplicate columns - keep base features, add only new advanced features
        overlapping_cols = [
            c for c in engineered_adv.columns if c in base_features.columns
        ]
        if overlapping_cols:
            logger.debug(
                "Dropping %d overlapping columns from advanced features",
                len(overlapping_cols),
            )
            engineered_adv = engineered_adv.drop(
                columns=overlapping_cols, errors="ignore"
            )
        merged = base_features.join(engineered_adv, how="inner")
        logger.info(
            "Fetch+Process complete for %s: base_cols=%d advanced_cols=%d merged=%d rows",
            symbol,
            len(base_features.columns),
            len(engineered_adv.columns),
            len(merged),
        )
        return merged

    @staticmethod
    def _calculate_rsi(series: pd.Series, period: int = 14) -> pd.Series:
        """Calculate Relative Strength Index."""
        # Ensure numeric dtype for TA math
        s = series.astype("float64")
        delta = s.diff()
        gain = (delta.clip(lower=0)).rolling(window=period).mean()
        loss = (-delta.clip(upper=0)).rolling(window=period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))

    @staticmethod
    def _calculate_macd(
        series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
    ) -> Tuple[pd.Series, pd.Series]:
        """Calculate MACD and signal line."""
        ema_fast = series.ewm(span=fast, adjust=False).mean()
        ema_slow = series.ewm(span=slow, adjust=False).mean()
        macd = ema_fast - ema_slow
        signal_line = macd.ewm(span=signal, adjust=False).mean()
        return macd, signal_line

    def batch_fetch(self, symbols: List[str], **kwargs) -> Dict[str, pd.DataFrame]:
        """
        Fetch data for multiple symbols.

        Args:
            symbols: List of stock symbols
            **kwargs: Additional arguments for fetch_market_data

        Returns:
            Dict mapping symbols to DataFrames
        """
        results = {}
        for symbol in symbols[: self._cfg("max_symbols_batch")]:
            df = self.fetch_market_data(symbol, **kwargs)
            if df is not None:
                results[symbol] = df
        logger.info("Batch fetched %d/%d symbols", len(results), len(symbols))
        return results

    def get_latest_price(self, symbol: str) -> Optional[float]:
        """Get most recent price for a symbol."""
        df = self.fetch_market_data(symbol, lookback_days=5)
        if df is not None and not df.empty:
            return float(df["close"].iloc[-1])
        return None

    def clear_cache(self, symbol: Optional[str] = None) -> None:
        """Clear cache for specific symbol or all symbols."""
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
