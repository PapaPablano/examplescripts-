#!/usr/bin/env python3
"""
Advanced Feature Engineering Pipeline
Implements patterns from ML stock dashboard best practices.
"""

import logging
import pandas as pd
import numpy as np
from typing import List, Optional

logger = logging.getLogger(__name__)


class AdvancedFeatureEngineer:
    """
    Complete feature engineering for stock data with advanced indicators.
    Based on industry best practices for time series forecasting.
    """

    def __init__(
        self,
        lag_windows: List[int] = None,
        rolling_windows: List[int] = None,
        use_decomposition: bool = True,
    ):
        """
        Initialize feature engineer.

        Args:
            lag_windows: Lag periods for historical features
            rolling_windows: Rolling window sizes for statistics
            use_decomposition: Whether to add STL decomposition features
        """
        self.lag_windows = lag_windows or [1, 3, 7, 14, 30]
        self.rolling_windows = rolling_windows or [7, 14, 30]
        self.use_decomposition = use_decomposition

    def engineer_all_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Apply complete feature engineering pipeline.

        Args:
            df: DataFrame with OHLCV data

        Returns:
            DataFrame with engineered features
        """
        if df is None or df.empty:
            return df

        df = df.copy()
        logger.info("Starting feature engineering on %d rows", len(df))

        # 1. Lag features
        df = self._create_lag_features(df)

        # 2. Rolling statistics
        df = self._create_rolling_features(df)

        # 3. Technical indicators (enhanced)
        df = self._add_technical_indicators(df)

        # 4. Time-based features
        df = self._create_time_features(df)

        # 5. Decomposition features
        if self.use_decomposition and len(df) >= 14:
            df = self._add_decomposition_features(df)

        # 6. Interaction features
        df = self._create_interaction_features(df)

        # Drop NaN rows from feature engineering
        original_len = len(df)
        df = df.dropna()
        logger.info(
            "Feature engineering complete: %d features, %d rows (dropped %d NaN rows)",
            len(df.columns),
            len(df),
            original_len - len(df),
        )

        return df

    def _create_lag_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create lagged price and volume features."""
        for window in self.lag_windows:
            df[f"close_lag_{window}"] = df["close"].shift(window)
            df[f"high_lag_{window}"] = df["high"].shift(window)
            df[f"low_lag_{window}"] = df["low"].shift(window)
            df[f"volume_lag_{window}"] = df["volume"].shift(window)

            # Price change lag
            df[f"price_change_lag_{window}"] = df["close"].pct_change(window)

        return df

    def _create_rolling_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create rolling window statistics."""
        for window in self.rolling_windows:
            # Moving averages (already exists in data_service, but ensure consistency)
            df[f"sma_{window}"] = df["close"].rolling(window).mean()
            df[f"ema_{window}"] = df["close"].ewm(span=window, adjust=False).mean()

            # Volatility measures
            df[f"rolling_std_{window}"] = df["close"].rolling(window).std()
            df[f"rolling_var_{window}"] = df["close"].rolling(window).var()

            # Support/Resistance levels
            df[f"rolling_min_{window}"] = df["close"].rolling(window).min()
            df[f"rolling_max_{window}"] = df["close"].rolling(window).max()

            # Range
            df[f"rolling_range_{window}"] = (
                df[f"rolling_max_{window}"] - df[f"rolling_min_{window}"]
            )

            # Volume statistics
            df[f"volume_sma_{window}"] = df["volume"].rolling(window).mean()
            df[f"volume_std_{window}"] = df["volume"].rolling(window).std()

            # Price to moving average ratio
            df[f"price_to_sma_{window}"] = df["close"] / df[f"sma_{window}"]

        return df

    def _add_technical_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add advanced technical indicators."""
        # MACD (already exists, ensure consistency)
        if "macd" not in df.columns:
            ema_fast = df["close"].ewm(span=12, adjust=False).mean()
            ema_slow = df["close"].ewm(span=26, adjust=False).mean()
            df["macd"] = ema_fast - ema_slow
            df["macd_signal"] = df["macd"].ewm(span=9, adjust=False).mean()
            df["macd_diff"] = df["macd"] - df["macd_signal"]

        # RSI (already exists, ensure consistency)
        if "rsi_14" not in df.columns:
            df["rsi_14"] = self._calculate_rsi(df["close"], period=14)

        # Bollinger Bands
        for window in [20]:
            sma = df["close"].rolling(window).mean()
            std = df["close"].rolling(window).std()
            df[f"bb_middle_{window}"] = sma
            df[f"bb_upper_{window}"] = sma + (2 * std)
            df[f"bb_lower_{window}"] = sma - (2 * std)
            df[f"bb_width_{window}"] = (
                df[f"bb_upper_{window}"] - df[f"bb_lower_{window}"]
            )
            df[f"bb_pband_{window}"] = (df["close"] - df[f"bb_lower_{window}"]) / df[
                f"bb_width_{window}"
            ]

        # ATR (Average True Range - volatility)
        high_low = df["high"] - df["low"]
        high_close = np.abs(df["high"] - df["close"].shift())
        low_close = np.abs(df["low"] - df["close"].shift())
        true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        df["atr_14"] = true_range.rolling(14).mean()

        # Momentum
        df["momentum_12"] = df["close"].pct_change(12)

        # Volume Rate of Change
        df["volume_roc_12"] = df["volume"].pct_change(12)

        # Stochastic Oscillator
        for window in [14]:
            df[f"stoch_k_{window}"] = (
                (df["close"] - df["low"].rolling(window).min())
                / (df["high"].rolling(window).max() - df["low"].rolling(window).min())
            ) * 100
            df[f"stoch_d_{window}"] = df[f"stoch_k_{window}"].rolling(3).mean()

        return df

    def _calculate_rsi(self, series: pd.Series, period: int = 14) -> pd.Series:
        """Calculate RSI indicator."""
        delta = series.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))

    def _create_time_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Extract time-based features with cyclical encoding."""
        df["year"] = df.index.year
        df["month"] = df.index.month
        df["quarter"] = df.index.quarter
        df["day"] = df.index.day
        df["dayofweek"] = df.index.dayofweek
        df["dayofyear"] = df.index.dayofyear
        df["weekofyear"] = df.index.isocalendar().week.astype(int)

        # Cyclical encoding (important for ML models)
        df["month_sin"] = np.sin(2 * np.pi * df["month"] / 12)
        df["month_cos"] = np.cos(2 * np.pi * df["month"] / 12)
        df["dayofweek_sin"] = np.sin(2 * np.pi * df["dayofweek"] / 7)
        df["dayofweek_cos"] = np.cos(2 * np.pi * df["dayofweek"] / 7)

        # Is weekend
        df["is_weekend"] = (df["dayofweek"] >= 5).astype(int)

        return df

    def _add_decomposition_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Add STL decomposition features (trend, seasonal, residual).
        Requires statsmodels.
        """
        try:
            from statsmodels.tsa.seasonal import STL

            if len(df) >= 14:  # Need minimum points for STL
                decomposition = STL(df["close"], seasonal=13).fit()
                df["trend"] = decomposition.trend
                df["seasonal"] = decomposition.seasonal
                df["residual"] = decomposition.resid

                # Ratios
                df["trend_to_price"] = df["trend"] / df["close"]

                # Seasonal strength
                var_resid = df["residual"].var()
                var_seasonal_resid = (df["seasonal"] + df["residual"]).var()
                if var_seasonal_resid != 0:
                    df["seasonal_strength"] = 1 - (var_resid / var_seasonal_resid)
                else:
                    df["seasonal_strength"] = 0

                logger.info("Added STL decomposition features")
        except ImportError:
            logger.warning("statsmodels not available, skipping decomposition features")
        except Exception as e:
            logger.warning("Decomposition failed: %s", e)

        return df

    def _create_interaction_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create interaction features for improved performance."""
        # Moving average crossovers
        if "sma_7" in df.columns and "sma_14" in df.columns:
            df["sma_7_14_ratio"] = df["sma_7"] / df["sma_14"]

        # Volatility trend interaction
        if "rolling_std_14" in df.columns and "trend" in df.columns:
            df["volatility_trend"] = df["rolling_std_14"] * df["trend"]

        # Momentum RSI interaction
        if "momentum_12" in df.columns and "rsi_14" in df.columns:
            df["momentum_rsi"] = df["momentum_12"] * (df["rsi_14"] / 100)

        # Volume price change interaction
        if "volume" in df.columns and "price_change_lag_1" in df.columns:
            df["volume_price_change"] = df["volume"] * df["price_change_lag_1"]

        # Bollinger Band position
        if "bb_upper_20" in df.columns:
            df["bb_position"] = (df["close"] - df["bb_lower_20"]) / (
                df["bb_upper_20"] - df["bb_lower_20"]
            )

        return df
