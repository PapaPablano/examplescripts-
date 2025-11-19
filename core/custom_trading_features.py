#!/usr/bin/env python3
"""
Custom Trading Features - Based on Your Trading Strategy

This implements YOUR exact trading process:
- Wave Analogy: Weekly/Daily = Current, 4hr = Decision, 10min/1hr = Preview
- SuperTrend AI: ATR(10), Factor 1-5, Trailing stop
- KDJ: Period 9, Smooth 3, J-D distance forecasting
- Bollinger Bands: Period 30, SMA, StdDev 2

Author: Your Trading Edge, Codified
Date: October 27, 2025
"""

import pandas as pd
import numpy as np
from typing import Dict, Tuple

# Try to import talib, fallback to manual implementation if not available
try:
    import talib
    TALIB_AVAILABLE = True
except ImportError:
    TALIB_AVAILABLE = False
    print("Warning: TA-Lib not available. Using manual implementations for technical indicators.")


class CustomTradingFeatures:
    """
    Your custom feature set based on wave analogy multi-timeframe strategy.

    Hierarchy:
    - Context (20%): Weekly/Daily - "The current"
    - Decision (50%): 4-hour - "Clearest vision"  
    - Preview (30%): 1hr/10min - "What's coming"
    """

    def __init__(self):
        # Your exact settings
        self.supertrend_atr_length = 10
        self.supertrend_factor_range = (1, 5)
        self.supertrend_factor_step = 0.5

        self.kdj_period = 9
        self.kdj_smooth = 3

        self.bb_period = 30
        self.bb_std = 2

    # ========================================================================
    # CORE INDICATOR CALCULATIONS
    # ========================================================================

    def calculate_kdj(self, df: pd.DataFrame, period: int = None) -> pd.DataFrame:
        """
        Calculate KDJ indicator with your settings (9, 3).

        Returns K, D, J values.
        """
        if period is None:
            period = self.kdj_period

        high = df['high']
        low = df['low']
        close = df['close']

        # Lowest low and highest high over period
        low_min = low.rolling(window=period).min()
        high_max = high.rolling(window=period).max()

        # RSV (Raw Stochastic Value)
        rsv = 100 * (close - low_min) / (high_max - low_min)
        rsv = rsv.fillna(50)  # Handle division by zero

        # K, D, J with smoothing
        K = rsv.ewm(alpha=1/self.kdj_smooth, adjust=False).mean()
        D = K.ewm(alpha=1/self.kdj_smooth, adjust=False).mean()
        J = 3 * K - 2 * D

        result = pd.DataFrame({
            'k': K,
            'd': D,
            'j': J
        }, index=df.index)

        return result

    def calculate_supertrend(self, df: pd.DataFrame, 
                            atr_length: int = None,
                            factor: float = 3.0) -> pd.DataFrame:
        """
        Calculate SuperTrend AI trailing stop.

        Your settings: ATR(10), Factor 1-5
        """
        if atr_length is None:
            atr_length = self.supertrend_atr_length

        high = df['high']
        low = df['low']
        close = df['close']

        # ATR calculation
        if TALIB_AVAILABLE:
            atr = talib.ATR(high.values, low.values, close.values, timeperiod=atr_length)
            atr = pd.Series(atr, index=df.index)
        else:
            # Manual ATR calculation
            atr = self._calculate_atr_manual(high, low, close, atr_length)

        # SuperTrend bands
        hl_avg = (high + low) / 2
        upper_band = hl_avg + (factor * atr)
        lower_band = hl_avg - (factor * atr)

        # SuperTrend calculation (trailing stop)
        supertrend = pd.Series(index=df.index, dtype=float)
        direction = pd.Series(index=df.index, dtype=int)  # 1 = bullish, -1 = bearish

        supertrend.iloc[0] = lower_band.iloc[0]
        direction.iloc[0] = 1

        for i in range(1, len(df)):
            # Trailing stop logic
            if close.iloc[i] > supertrend.iloc[i-1]:
                supertrend.iloc[i] = lower_band.iloc[i]
                direction.iloc[i] = 1
            elif close.iloc[i] < supertrend.iloc[i-1]:
                supertrend.iloc[i] = upper_band.iloc[i]
                direction.iloc[i] = -1
            else:
                supertrend.iloc[i] = supertrend.iloc[i-1]
                direction.iloc[i] = direction.iloc[i-1]

            # Adjust supertrend based on direction
            if direction.iloc[i] == 1:
                if supertrend.iloc[i] < supertrend.iloc[i-1]:
                    supertrend.iloc[i] = supertrend.iloc[i-1]
            else:
                if supertrend.iloc[i] > supertrend.iloc[i-1]:
                    supertrend.iloc[i] = supertrend.iloc[i-1]

        result = pd.DataFrame({
            'supertrend': supertrend,
            'direction': direction,
            'atr': atr
        }, index=df.index)

        return result

    def _calculate_atr_manual(self, high: pd.Series, low: pd.Series, close: pd.Series, period: int) -> pd.Series:
        """Manual ATR calculation as fallback when TA-Lib is not available."""
        # True Range calculation
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        
        true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        
        # ATR as rolling mean of true range
        atr = true_range.rolling(window=period).mean()
        
        return atr

    def _calculate_macd_manual(self, close: pd.Series) -> tuple:
        """Manual MACD calculation as fallback when TA-Lib is not available."""
        # Calculate EMAs
        ema_12 = close.ewm(span=12).mean()
        ema_26 = close.ewm(span=26).mean()
        
        # MACD line
        macd = ema_12 - ema_26
        
        # Signal line (9-period EMA of MACD)
        macd_signal = macd.ewm(span=9).mean()
        
        # Histogram
        macd_hist = macd - macd_signal
        
        return macd.values, macd_signal.values, macd_hist.values

    def calculate_bollinger_bands(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate Bollinger Bands with your settings: SMA(30), StdDev 2.
        """
        close = df['close']

        # Middle band (SMA)
        middle = close.rolling(window=self.bb_period).mean()

        # Standard deviation
        std = close.rolling(window=self.bb_period).std()

        # Upper and lower bands
        upper = middle + (self.bb_std * std)
        lower = middle - (self.bb_std * std)

        # Band width (volatility measure)
        width = (upper - lower) / middle

        # Price position within bands (0 = lower, 1 = upper)
        position = (close - lower) / (upper - lower)
        position = position.clip(0, 1)  # Clamp to [0, 1]

        result = pd.DataFrame({
            'bb_upper': upper,
            'bb_middle': middle,
            'bb_lower': lower,
            'bb_width': width,
            'bb_position': position
        }, index=df.index)

        return result

    # ========================================================================
    # FEATURE GENERATION BY TIMEFRAME
    # ========================================================================

    def create_context_features(self, daily_df: pd.DataFrame, 
                               weekly_df: pd.DataFrame) -> pd.DataFrame:
        """
        Tier 1: CONTEXT FEATURES (20% weight)

        Your concept: "The current" - long-term direction and strength
        Weekly/Daily tell you the "wave size" to expect.
        """
        features = pd.DataFrame(index=daily_df.index)

        # Daily KDJ
        daily_kdj = self.calculate_kdj(daily_df)
        daily_st = self.calculate_supertrend(daily_df)

        # Weekly KDJ (need to align to daily index)
        weekly_kdj = self.calculate_kdj(weekly_df)
        weekly_st = self.calculate_supertrend(weekly_df)

        # Resample weekly to daily frequency (forward fill)
        weekly_kdj_daily = weekly_kdj.reindex(daily_df.index, method='ffill')
        weekly_st_daily = weekly_st.reindex(daily_df.index, method='ffill')

        # Feature 1-2: J-D Distance (your "wave size" indicator)
        features['daily_kdj_j_d_distance'] = (daily_kdj['j'] - daily_kdj['d']).abs()
        features['weekly_kdj_j_d_distance'] = (weekly_kdj_daily['j'] - weekly_kdj_daily['d']).abs()

        # Feature 3: Is J moving toward or away from D? (momentum direction)
        daily_j_d_dist = features['daily_kdj_j_d_distance']
        features['daily_kdj_j_moving_to_d'] = (
            daily_j_d_dist - daily_j_d_dist.shift(1)
        ) / (daily_j_d_dist.shift(1) + 1e-10)  # Avoid division by zero

        # Feature 4-6: SuperTrend context
        features['daily_supertrend_bullish'] = (daily_st['direction'] == 1).astype(int)
        features['daily_supertrend_strength'] = daily_st['atr']  # ATR as strength
        features['weekly_supertrend_bullish'] = (weekly_st_daily['direction'] == 1).astype(int)

        # Feature 7: Context alignment (daily and weekly agree?)
        features['context_alignment'] = (
            features['daily_supertrend_bullish'] == features['weekly_supertrend_bullish']
        ).astype(int)

        # Feature 8: Expected wave size (your concept: large distance = big moves)
        features['expected_wave_size'] = (
            features['daily_kdj_j_d_distance'] + features['weekly_kdj_j_d_distance']
        ) / 2

        return features

    def create_decision_features(self, df_4hr: pd.DataFrame) -> pd.DataFrame:
        """
        Tier 2: DECISION FEATURES (50% weight)

        Your concept: "Clearest vision for decision making"
        4-hour is your primary entry/exit timeframe.
        """
        features = pd.DataFrame(index=df_4hr.index)

        # Calculate all 4hr indicators
        kdj_4hr = self.calculate_kdj(df_4hr)
        st_4hr = self.calculate_supertrend(df_4hr)
        bb_4hr = self.calculate_bollinger_bands(df_4hr)

        # MACD for confirmation
        if TALIB_AVAILABLE:
            macd, macd_signal, macd_hist = talib.MACD(
                df_4hr['close'].values,
                fastperiod=12, slowperiod=26, signalperiod=9
            )
        else:
            # Manual MACD calculation
            macd, macd_signal, macd_hist = self._calculate_macd_manual(df_4hr['close'])

        # Feature 9-11: SuperTrend (your primary signal)
        features['4hr_supertrend_bullish'] = (st_4hr['direction'] == 1).astype(int)
        features['4hr_supertrend_strength'] = st_4hr['atr']
        features['4hr_price_above_supertrend'] = (
            df_4hr['close'] > st_4hr['supertrend']
        ).astype(int)

        # Feature 12-13: KDJ J-D distance and crosses (your forecast)
        features['4hr_kdj_j_d_distance'] = (kdj_4hr['j'] - kdj_4hr['d']).abs()

        # Detect crosses
        j_above_d = kdj_4hr['j'] > kdj_4hr['d']
        j_above_d_prev = j_above_d.shift(1)

        # Handle NaN values in boolean operations
        features['4hr_kdj_j_d_cross_up'] = (
            j_above_d & j_above_d_prev.notna() & (j_above_d_prev == False)
        ).astype(int)

        features['4hr_kdj_j_d_cross_down'] = (
            j_above_d.notna() & (j_above_d == False) & j_above_d_prev
        ).astype(int)

        # Feature 14: SuperTrend support test (your confidence booster)
        # "Drops below but pops back up = held"
        price = df_4hr['close']
        st_line = st_4hr['supertrend']

        below_st = price < st_line
        below_st_prev = below_st.shift(1)
        above_st = price > st_line

        features['4hr_supertrend_support_test'] = (
            below_st_prev & above_st  # Was below, now above
        ).astype(int)

        # Feature 15: SuperTrend value declining (your exit signal)
        features['4hr_supertrend_value_declining'] = (
            st_4hr['atr'] < st_4hr['atr'].shift(1)
        ).astype(int)

        # Feature 16-17: MACD confirmation
        macd_series = pd.Series(macd, index=df_4hr.index)
        macd_signal_series = pd.Series(macd_signal, index=df_4hr.index)

        features['4hr_macd_d_bearish'] = (macd_series < macd_signal_series).astype(int)
        features['4hr_kdj_macd_agreement'] = (
            ((kdj_4hr['j'] > kdj_4hr['d']) & (macd_series > macd_signal_series)) |
            ((kdj_4hr['j'] < kdj_4hr['d']) & (macd_series < macd_signal_series))
        ).astype(int)

        # Feature 18-22: Bollinger Bands (your trend confirmation)
        features['4hr_bollinger_position'] = bb_4hr['bb_position']
        features['4hr_bollinger_width'] = bb_4hr['bb_width']

        # Bands narrowing?
        features['4hr_bollinger_narrowing'] = (
            bb_4hr['bb_width'] < bb_4hr['bb_width'].shift(5).rolling(5).mean()
        ).astype(int)

        # Riding upper/lower band?
        features['4hr_bollinger_riding_upper'] = (bb_4hr['bb_position'] > 0.9).astype(int)
        features['4hr_bollinger_riding_lower'] = (bb_4hr['bb_position'] < 0.1).astype(int)

        # Rejection from bands?
        hit_upper = bb_4hr['bb_position'].shift(1) > 0.95
        fell_from_upper = bb_4hr['bb_position'] < bb_4hr['bb_position'].shift(1)

        hit_lower = bb_4hr['bb_position'].shift(1) < 0.05
        rose_from_lower = bb_4hr['bb_position'] > bb_4hr['bb_position'].shift(1)

        features['4hr_bollinger_rejection'] = (
            (hit_upper & fell_from_upper) | (hit_lower & rose_from_lower)
        ).astype(int)

        return features

    def create_preview_features(self, df_1hr: pd.DataFrame,
                               df_10min: pd.DataFrame) -> pd.DataFrame:
        """
        Tier 3: PREVIEW FEATURES (30% weight)

        Your concept: "10min and 1hr scale into longer timeframes"
        Early warning system for what's coming.
        """
        features = pd.DataFrame(index=df_1hr.index)

        # 1-hour indicators
        kdj_1hr = self.calculate_kdj(df_1hr)
        st_1hr = self.calculate_supertrend(df_1hr)

        # 10-min indicators (resample to 1hr)
        kdj_10min = self.calculate_kdj(df_10min)
        st_10min = self.calculate_supertrend(df_10min)

        # Resample 10min to 1hr
        kdj_10min_1hr = kdj_10min.reindex(df_1hr.index, method='ffill')
        st_10min_1hr = st_10min.reindex(df_1hr.index, method='ffill')

        # Feature 23-24: 1hr KDJ
        features['1hr_kdj_j_d_distance'] = (kdj_1hr['j'] - kdj_1hr['d']).abs()
        features['1hr_supertrend_bullish'] = (st_1hr['direction'] == 1).astype(int)

        # Feature 25: 10min KDJ
        features['10min_kdj_j_d_distance'] = (kdj_10min_1hr['j'] - kdj_10min_1hr['d']).abs()
        features['10min_supertrend_bullish'] = (st_10min_1hr['direction'] == 1).astype(int)

        # Feature 26: Preview alignment (10min and 1hr agree?)
        features['preview_alignment'] = (
            features['10min_supertrend_bullish'] == features['1hr_supertrend_bullish']
        ).astype(int)

        # Feature 27-28: Momentum cascade (your theory)
        # "Momentum building from short to long TF"
        features['preview_momentum_building'] = (
            features['10min_kdj_j_d_distance'] > features['1hr_kdj_j_d_distance']
        ).astype(int)

        features['preview_momentum_weakening'] = (
            features['10min_kdj_j_d_distance'] < features['1hr_kdj_j_d_distance']
        ).astype(int)

        # Feature 29-30: KDJ crosses on 10min
        j_above_d_10min = kdj_10min_1hr['j'] > kdj_10min_1hr['d']
        j_above_d_10min_prev = j_above_d_10min.shift(1)

        # Handle NaN values in boolean operations
        features['10min_kdj_j_d_cross_up'] = (
            j_above_d_10min & j_above_d_10min_prev.notna() & (j_above_d_10min_prev == False)
        ).astype(int)

        features['10min_kdj_j_d_cross_down'] = (
            j_above_d_10min.notna() & (j_above_d_10min == False) & j_above_d_10min_prev
        ).astype(int)

        return features

    def create_composite_features(self, context_features: pd.DataFrame,
                                  decision_features: pd.DataFrame,
                                  preview_features: pd.DataFrame) -> pd.DataFrame:
        """
        High-level composite features combining all tiers.

        Your trading rules translated to features.
        """
        # Merge all features
        all_features = context_features.join(decision_features, how='outer')
        all_features = all_features.join(preview_features, how='outer')

        composite = pd.DataFrame(index=all_features.index)

        # Composite 1: HIGH CONFIDENCE LONG
        # "Big waves expected + 4hr bullish + strong momentum + preview building"
        composite['high_confidence_long'] = (
            (all_features['expected_wave_size'] > 20) &
            (all_features['4hr_supertrend_bullish'] == 1) &
            (all_features['4hr_kdj_j_d_distance'] > 15) &
            (all_features['4hr_price_above_supertrend'] == 1) &
            (all_features['preview_momentum_building'] == 1)
        ).astype(int)

        # Composite 2: EXIT SIGNAL FORMING
        # "Price broke ST + declining + MACD bearish + KDJ bearish"
        composite['exit_signal_forming'] = (
            (all_features['4hr_price_above_supertrend'] == 0) &
            (all_features['4hr_supertrend_value_declining'] == 1) &
            (all_features['4hr_macd_d_bearish'] == 1)
        ).astype(int)

        # Composite 3: SUPPORT HELD
        # "Tested ST and bounced back"
        composite['support_held'] = (
            (all_features['4hr_supertrend_support_test'] == 1) &
            (all_features['4hr_supertrend_bullish'] == 1) &
            (all_features['4hr_macd_d_bearish'] == 0)
        ).astype(int)

        # Composite 4: TREND CHANGE IMMINENT
        # "Bands narrowing + rejection"
        composite['trend_change_imminent'] = (
            (all_features['4hr_bollinger_narrowing'] == 1) &
            (all_features['4hr_bollinger_rejection'] == 1)
        ).astype(int)

        # Composite 5: WAVE CASCADE ALIGNED
        # "All timeframes showing aligned momentum"
        composite['wave_cascade_aligned'] = (
            (all_features['preview_momentum_building'] == 1) &
            (all_features['4hr_kdj_macd_agreement'] == 1) &
            (all_features['context_alignment'] == 1)
        ).astype(int)

        return composite

    def create_all_features(self, df_10min: pd.DataFrame,
                           df_1hr: pd.DataFrame,
                           df_4hr: pd.DataFrame,
                           df_daily: pd.DataFrame,
                           df_weekly: pd.DataFrame) -> pd.DataFrame:
        """
        Generate complete feature set across all timeframes.

        Returns DataFrame with all 40 features aligned to 4hr timeframe.
        """
        # Ensure all DataFrames have timezone-naive indices
        df_10min.index = df_10min.index.tz_localize(None) if df_10min.index.tz is not None else df_10min.index
        df_1hr.index = df_1hr.index.tz_localize(None) if df_1hr.index.tz is not None else df_1hr.index
        df_4hr.index = df_4hr.index.tz_localize(None) if df_4hr.index.tz is not None else df_4hr.index
        df_daily.index = df_daily.index.tz_localize(None) if df_daily.index.tz is not None else df_daily.index
        df_weekly.index = df_weekly.index.tz_localize(None) if df_weekly.index.tz is not None else df_weekly.index

        print("Generating context features (daily/weekly)...")
        context_features = self.create_context_features(df_daily, df_weekly)

        print("Generating decision features (4hr)...")
        decision_features = self.create_decision_features(df_4hr)

        print("Generating preview features (1hr/10min)...")
        preview_features = self.create_preview_features(df_1hr, df_10min)

        print("Creating composite features...")
        composite_features = self.create_composite_features(
            context_features, decision_features, preview_features
        )

        # Align all to 4hr timeframe
        context_4hr = context_features.reindex(df_4hr.index, method='ffill')
        preview_4hr = preview_features.reindex(df_4hr.index, method='ffill')

        # Combine all features
        all_features = pd.concat([
            decision_features,
            context_4hr,
            preview_4hr,
            composite_features
        ], axis=1)

        # Fill NaN values
        all_features = all_features.fillna(method='ffill').fillna(0)

        print(f"Generated {len(all_features.columns)} features")
        print(f"Samples: {len(all_features)}")

        return all_features


def create_custom_trading_features(df_10min: pd.DataFrame,
                                   df_1hr: pd.DataFrame,
                                   df_4hr: pd.DataFrame,
                                   df_daily: pd.DataFrame,
                                   df_weekly: pd.DataFrame) -> pd.DataFrame:
    """
    Convenience function to generate all custom features.

    Args:
        df_10min, df_1hr, df_4hr, df_daily, df_weekly: OHLCV DataFrames

    Returns:
        DataFrame with all features aligned to 4hr timeframe
    """
    generator = CustomTradingFeatures()
    return generator.create_all_features(
        df_10min, df_1hr, df_4hr, df_daily, df_weekly
    )
