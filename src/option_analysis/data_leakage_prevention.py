"""Leakage prevention utilities ensuring forward-only processing."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, List, Sequence

import numpy as np
import pandas as pd

from . import technical_indicators


@dataclass(slots=True)
class TimeSplitResult:
    """Result of time-based splitting with optional warnings."""

    train: pd.DataFrame
    validation: pd.DataFrame
    test: pd.DataFrame
    warnings: List[str] = field(default_factory=list)


@dataclass(slots=True)
class LeakageReport:
    """Summary of leakage validation checks."""

    passed: bool
    issues: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


@dataclass(slots=True)
class DataLeakagePrevention:
    """Utilities that enforce forward-only feature engineering and validation."""

    timestamp_col: str = "timestamp"
    target_col: str = "target"
    feature_prefix: str = "feature"

    def create_time_based_splits(
        self,
        frame: pd.DataFrame,
        train_ratio: float = 0.6,
        validation_ratio: float = 0.2,
        test_ratio: float = 0.2,
        minimum_test_rows: int = 150,
        minimum_test_span_days: int = 180,
    ) -> TimeSplitResult:
        if not np.isclose(train_ratio + validation_ratio + test_ratio, 1.0):
            raise ValueError("Split ratios must sum to 1.0")

        ordered = self._prepare_frame(frame)
        n_rows = len(ordered)
        if n_rows == 0:
            raise ValueError("Cannot split empty frame")

        train_end = int(n_rows * train_ratio)
        val_end = train_end + int(n_rows * validation_ratio)

        train = ordered.iloc[:train_end].copy()
        validation = ordered.iloc[train_end:val_end].copy()
        test = ordered.iloc[val_end:].copy()

        warnings: List[str] = []
        if len(test) < minimum_test_rows:
            warnings.append(
                f"Test set has {len(test)} rows; expected at least {minimum_test_rows}."
            )
        if len(test) > 0:
            span_days = (test[self.timestamp_col].max() - test[self.timestamp_col].min()).days
            if span_days < minimum_test_span_days:
                warnings.append(
                    f"Test span is {span_days} days; expected at least {minimum_test_span_days} days."
                )

        gaps = self._detect_gaps(ordered[self.timestamp_col])
        warnings.extend(gaps)

        return TimeSplitResult(train=train, validation=validation, test=test, warnings=warnings)

    def create_forward_only_features(
        self,
        frame: pd.DataFrame,
        price_col: str = "close",
        volume_col: str = "volume",
        lags: Sequence[int] = (1, 2, 5, 10),
        returns_windows: Sequence[int] = (1, 5, 10),
        rolling_windows: Sequence[int] = (5, 10, 20),
        enable_supertrend: bool | None = None,
        timeframe: str | None = None,
    ) -> pd.DataFrame:
        """
        Create forward-only features with SuperTrend AI replacing moving averages.
        
        SuperTrend AI uses K-means clustering to adaptively optimize ATR multiplier
        parameters, providing volatility-aware trend detection superior to static
        moving averages across all timeframes.
        
        Args:
            frame: Input DataFrame with OHLCV data
            price_col: Price column name (default: 'close')
            volume_col: Volume column name (default: 'volume')
            lags: Lag periods for price features
            returns_windows: Windows for return calculations
            rolling_windows: Windows for rolling statistics (used for std only)
            enable_supertrend: Override SuperTrend AI (None=enabled by default)
            timeframe: Timeframe identifier (informational only)
        
        Returns:
            DataFrame with engineered features including SuperTrend AI
        """
        # SuperTrend AI is now enabled by default for all timeframes
        if enable_supertrend is None:
            enable_supertrend = True
        
        ordered = self._prepare_frame(frame)
        features = ordered.copy()

        price_series = ordered[price_col]
        volume_series = ordered[volume_col] if volume_col in ordered else None

        for lag in lags:
            features[f"{price_col}_lag_{lag}"] = price_series.shift(lag)
        
        # Optional Enhancement 1: Add multi-period lags for richer temporal patterns
        for additional_lag in [3, 5, 10]:
            if additional_lag not in lags:
                features[f"{price_col}_lag_{additional_lag}"] = price_series.shift(additional_lag)
        
        for window in returns_windows:
            features[f"{price_col}_return_{window}"] = price_series.pct_change(periods=window)

        # Rolling statistics (volatility only - MAs replaced by SuperTrend AI)
        for window in rolling_windows:
            shifted = price_series.shift(1)
            features[f"{price_col}_std_{window}"] = shifted.rolling(window, min_periods=window).std()
            
            # Optional Enhancement 2: Add relative volatility as % of mean
            features[f"{price_col}_volatility_{window}_pct"] = (
                shifted.rolling(window, min_periods=window).std() /
                shifted.rolling(window, min_periods=window).mean()
            )
            
            if volume_series is not None:
                features[f"{volume_col}_ma_{window}"] = volume_series.shift(1).rolling(window, min_periods=window).mean()

        rsi = self._compute_rsi(price_series)
        kdj_features = self._compute_kdj(frame, price_col)
        
        # SuperTrend AI replaces moving averages for all timeframes
        if enable_supertrend:
            supertrend_features = self._compute_supertrend_ai(frame, price_col)
        else:
            supertrend_features = pd.DataFrame(index=frame.index)
        
        macd, signal = self._compute_macd(price_series)
        upper, lower = self._compute_bollinger(price_series)

        features[f"{price_col}_rsi_14"] = rsi
        # Integrate KDJ features (momentum oscillators)
        for col in kdj_features.columns:
            features[f"{price_col}_{col}"] = kdj_features[col]
        # Integrate SuperTrend AI features (replaces moving averages)
        for col in supertrend_features.columns:
            features[f"{price_col}_{col}"] = supertrend_features[col]
        features[f"{price_col}_macd"] = macd
        features[f"{price_col}_macd_signal"] = signal
        features[f"{price_col}_bollinger_upper"] = upper
        features[f"{price_col}_bollinger_lower"] = lower

        return features

    def validate_no_future_leakage(
        self,
        frame: pd.DataFrame,
        feature_columns: Iterable[str],
        correlation_threshold: float = 0.995,
    ) -> LeakageReport:
        issues: List[str] = []
        warnings: List[str] = []

        ordered = self._prepare_frame(frame)
        if not ordered[self.timestamp_col].is_monotonic_increasing:
            issues.append("Timestamp column is not strictly increasing.")

        suspicious_keywords = {"future", "lead", "next"}
        flagged = [col for col in feature_columns if any(k in col.lower() for k in suspicious_keywords)]
        if flagged:
            issues.append(f"Suspicious feature names detected: {flagged}")

        available_features = [col for col in feature_columns if col in ordered]
        if self.target_col in ordered and available_features:
            corr = ordered[available_features + [self.target_col]].corr()[self.target_col]
            corr = corr.drop(self.target_col)
            high_corr = corr[np.abs(corr) >= correlation_threshold].index.tolist()
            if high_corr:
                warnings.append(
                    "High absolute correlation with target detected for: " + ", ".join(high_corr)
                )

        technical_checks = self._audit_technical_indicators(ordered)
        warnings.extend(technical_checks)

        passed = not issues
        return LeakageReport(passed=passed, issues=issues, warnings=warnings)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _prepare_frame(self, frame: pd.DataFrame) -> pd.DataFrame:
        if self.timestamp_col not in frame:
            raise KeyError(f"Column '{self.timestamp_col}' not present in frame")
        ordered = frame.copy()
        ordered[self.timestamp_col] = pd.to_datetime(ordered[self.timestamp_col], errors="coerce")
        ordered = ordered.dropna(subset=[self.timestamp_col])
        ordered = ordered.sort_values(self.timestamp_col).reset_index(drop=True)
        return ordered

    def _detect_gaps(self, index: pd.Series) -> List[str]:
        diffs = index.diff().dropna()
        if diffs.empty:
            return []
        median = diffs.median()
        if pd.isna(median) or median == pd.Timedelta(0):
            return []
        gaps = diffs[diffs > median * 5]
        return [f"Detected {len(gaps)} large temporal gaps in dataset"] if not gaps.empty else []

    def _compute_rsi(self, series: pd.Series, period: int = 14) -> pd.Series:
        delta = series.diff()
        up = delta.clip(lower=0)
        down = -delta.clip(upper=0)
        avg_gain = up.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
        avg_loss = down.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        return rsi.shift(1)

    def _compute_kdj(self, frame: pd.DataFrame, price_col: str = "close", period: int = 9) -> pd.DataFrame:
        """
        Compute KDJ (Stochastic) indicator features.
        
        Requires 'high' and 'low' columns for proper KDJ calculation.
        Falls back to RSI if high/low not available.
        
        Args:
            frame: DataFrame with OHLCV data
            price_col: Name of price column (default 'close')
            period: KDJ lookback period (default 9)
        
        Returns:
            DataFrame with kdj_k, kdj_d, kdj_j, j_minus_d, j_position_relative_d columns
        """
        # Check if we have high/low for proper KDJ calculation
        if 'high' in frame.columns and 'low' in frame.columns and price_col in frame.columns:
            try:
                kdj_df = technical_indicators.calculate_kdj(frame, period=period)
                # Shift KDJ features to avoid data leakage (use past values only)
                return kdj_df.shift(1)
            except Exception:
                # Fallback: return empty DataFrame if calculation fails
                return pd.DataFrame(index=frame.index)
        else:
            # Fallback: return empty DataFrame if required columns missing
            return pd.DataFrame(index=frame.index)

    def _compute_supertrend_ai(
        self,
        frame: pd.DataFrame,
        price_col: str = "close",
        atr_length: int = 10,
        min_mult: float = 1.0,
        max_mult: float = 5.0,
    ) -> pd.DataFrame:
        """
        Compute SuperTrend AI features (volatility-aware regime detection).
        
        Uses K-means clustering to adaptively select optimal ATR multiplier
        based on historical performance. Adds 5 meta-features for enhanced
        volatility regime detection.
        
        Args:
            frame: DataFrame with OHLCV data
            price_col: Name of price column (default 'close')
            atr_length: ATR period (default 10)
            min_mult: Minimum ATR multiplier (default 1.0)
            max_mult: Maximum ATR multiplier (default 5.0)
        
        Returns:
            DataFrame with columns:
                - supertrend: Dynamic trailing stop level
                - trend_flag: 1=bullish, -1=bearish regime identifier
                - perf_ama: Adaptive MA weighted by cluster performance
                - supertrend_factor: Factor from "best" cluster
                - perf_index: Performance strength indicator
        """
        # Check if we have OHLC data for SuperTrend calculation
        required = {'open', 'high', 'low', price_col}
        if not required.issubset(frame.columns):
            return pd.DataFrame(index=frame.index)
        
        try:
            from .supertrend_ai import SuperTrendAI
            
            # Initialize SuperTrend AI
            st_ai = SuperTrendAI(
                df=frame,
                atr_length=atr_length,
                min_mult=min_mult,
                max_mult=max_mult,
                step=0.5,
                perf_alpha=0.1,  # Harmonized: Use LuxAlgo standard (0.1) consistently
                from_cluster='Best',
                max_iter=500,
                max_data=10000,
            )
            
            # Calculate SuperTrend AI features
            result_df, info = st_ai.calculate()
            
            # Extract the 5 key features for ML
            features = pd.DataFrame(index=frame.index)
            features['supertrend'] = result_df['supertrend']
            features['trend_flag'] = result_df['trend']
            features['perf_ama'] = result_df['perf_ama']
            
            # Broadcast scalar values to all rows
            features['supertrend_factor'] = float(result_df['target_factor'].iloc[0])
            features['perf_index'] = float(info['performance_index'])
            
            # Shift all features to prevent lookahead
            return features.shift(1)
            
        except Exception as e:
            # Fallback: return empty DataFrame if calculation fails
            return pd.DataFrame(index=frame.index)

    def _compute_macd(
        self,
        series: pd.Series,
        fast: int = 12,
        slow: int = 26,
        signal_span: int = 9,
    ) -> tuple[pd.Series, pd.Series]:
        ema_fast = series.ewm(span=fast, adjust=False).mean().shift(1)
        ema_slow = series.ewm(span=slow, adjust=False).mean().shift(1)
        macd = ema_fast - ema_slow
        signal = macd.ewm(span=signal_span, adjust=False).mean().shift(1)
        return macd, signal

    def _compute_bollinger(
        self,
        series: pd.Series,
        window: int = 20,
        num_std: float = 2.0,
    ) -> tuple[pd.Series, pd.Series]:
        shifted = series.shift(1)
        mean = shifted.rolling(window, min_periods=window).mean()
        std = shifted.rolling(window, min_periods=window).std()
        upper = mean + num_std * std
        lower = mean - num_std * std
        return upper, lower

    def _audit_technical_indicators(self, frame: pd.DataFrame) -> List[str]:
        warnings: List[str] = []
        rsi_cols = [col for col in frame.columns if col.endswith("rsi_14")]
        for col in rsi_cols:
            series = frame[col].dropna()
            if not series.empty:
                if series.min() < 0 or series.max() > 100:
                    warnings.append(f"RSI column '{col}' outside [0, 100] range")
        bollinger_pairs = {
            col.replace("_bollinger_upper", ""): col
            for col in frame.columns
            if col.endswith("_bollinger_upper")
        }
        for base, upper_col in bollinger_pairs.items():
            lower_col = f"{base}_bollinger_lower"
            if lower_col in frame:
                upper = frame[upper_col]
                lower = frame[lower_col]
                if ((upper - lower) < 0).any():
                    warnings.append(f"Bollinger bands inverted for base '{base}'")
        return warnings
