import pandas as pd
import numpy as np
from ta import momentum, trend, volatility
from statsmodels.tsa.seasonal import seasonal_decompose


class FeatureEngineer:
    """Complete feature engineering for stock data"""

    def __init__(self, lag_windows=[1, 3, 7, 14, 30], rolling_windows=[7, 14, 30]):
        self.lag_windows = lag_windows
        self.rolling_windows = rolling_windows

    def engineer_all_features(self, df):
        """Apply all feature engineering techniques"""
        # Ensure datetime index
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)

        df = df.copy()

        # 1. LAG FEATURES
        df = self._create_lag_features(df)

        # 2. ROLLING STATISTICS
        df = self._create_rolling_features(df)

        # 3. TECHNICAL INDICATORS
        df = self._add_technical_indicators(df)

        # 4. TIME-BASED FEATURES
        df = self._create_time_features(df)

        # 5. DECOMPOSITION FEATURES
        df = self._add_decomposition_features(df)

        # 6. INTERACTION FEATURES
        df = self._create_interaction_features(df)

        # Drop NaN rows from lag/rolling operations
        df = df.dropna()

        return df

    def _create_lag_features(self, df):
        """Create lagged price features"""
        for window in self.lag_windows:
            df[f"close_lag_{window}"] = df["Close"].shift(window)
            df[f"high_lag_{window}"] = df["High"].shift(window)
            df[f"low_lag_{window}"] = df["Low"].shift(window)
            df[f"volume_lag_{window}"] = df["Volume"].shift(window)

            # Price change lag
            df[f"price_change_lag_{window}"] = df["Close"].pct_change(window)

        return df

    def _create_rolling_features(self, df):
        """Create rolling window statistics"""
        for window in self.rolling_windows:
            # Moving averages
            df[f"sma_{window}"] = df["Close"].rolling(window).mean()
            df[f"ema_{window}"] = df["Close"].ewm(span=window).mean()

            # Volatility
            df[f"rolling_std_{window}"] = df["Close"].rolling(window).std()
            df[f"rolling_var_{window}"] = df["Close"].rolling(window).var()

            # Min/Max (support/resistance)
            df[f"rolling_min_{window}"] = df["Close"].rolling(window).min()
            df[f"rolling_max_{window}"] = df["Close"].rolling(window).max()

            # Range
            df[f"rolling_range_{window}"] = (
                df[f"rolling_max_{window}"] - df[f"rolling_min_{window}"]
            )

            # Volume stats
            df[f"volume_sma_{window}"] = df["Volume"].rolling(window).mean()

            # Price to moving average ratio
            df[f"price_to_sma_{window}"] = df["Close"] / df[f"sma_{window}"]

        return df

    def _add_technical_indicators(self, df):
        """Add technical analysis indicators"""
        # MACD
        macd = trend.MACD(df["Close"])
        df["macd"] = macd.macd()
        df["macd_signal"] = macd.macd_signal()
        df["macd_diff"] = macd.macd_diff()

        # RSI
        df["rsi"] = momentum.RSIIndicator(df["Close"], window=14).rsi()

        # Bollinger Bands
        bb = volatility.BollingerBands(df["Close"], window=20, window_dev=2)
        df["bb_upper"] = bb.bollinger_hband()
        df["bb_lower"] = bb.bollinger_lband()
        df["bb_middle"] = bb.bollinger_mavg()
        df["bb_width"] = (df["bb_upper"] - df["bb_lower"]) / df["bb_middle"]

        # Stochastic Oscillator
        stoch = momentum.StochasticOscillator(
            df["High"], df["Low"], df["Close"], window=14, smooth_window=3
        )
        df["stoch_k"] = stoch.stoch()
        df["stoch_d"] = stoch.stoch_signal()

        # Williams %R
        df["williams_r"] = momentum.WilliamsRIndicator(
            df["High"], df["Low"], df["Close"], lbp=14
        ).williams_r()

        # Average True Range
        atr = volatility.AverageTrueRange(df["High"], df["Low"], df["Close"], window=14)
        df["atr"] = atr.average_true_range()

        return df

    def _create_time_features(self, df):
        """Create time-based features"""
        df = df.copy()
        df["day_of_week"] = df.index.dayofweek
        df["month"] = df.index.month
        df["quarter"] = df.index.quarter
        df["is_weekend"] = df["day_of_week"].isin([5, 6]).astype(int)

        # If intraday data
        if hasattr(df.index, "hour"):
            df["hour"] = df.index.hour
            df["is_market_open"] = ((df["hour"] >= 9) & (df["hour"] <= 16)).astype(int)
        else:
            df["is_market_open"] = 1  # Assume daily open

        return df

    def _add_decomposition_features(self, df):
        """Add seasonal decomposition features"""
        try:
            decomp = seasonal_decompose(
                df["Close"], model="additive", period=5
            )  # Assuming weekly
            df["trend"] = decomp.trend
            df["seasonal"] = decomp.seasonal
            df["resid"] = decomp.resid
        except Exception as e:
            print(f"Decomposition failed: {e}")
            df["trend"] = np.nan
            df["seasonal"] = np.nan
            df["resid"] = np.nan

        return df

    def _create_interaction_features(self, df):
        """Create interaction features between indicators"""
        # RSI * MACD interaction
        df["rsi_macd_interaction"] = df["rsi"] * df["macd"]

        # Price position in Bollinger Bands
        df["bb_position"] = (df["Close"] - df["bb_lower"]) / (
            df["bb_upper"] - df["bb_lower"]
        )

        # Volume-price interaction
        if "volume_sma_14" in df.columns:
            df["volume_price_ratio"] = df["Volume"] / df["volume_sma_14"]

        # Volatility * Volume
        if "rolling_std_14" in df.columns:
            df["volatility_volume"] = df["rolling_std_14"] * df["Volume"]

        return df
