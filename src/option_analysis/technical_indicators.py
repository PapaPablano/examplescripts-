"""Technical indicators module for feature engineering.

Provides KDJ (Stochastic) and other technical indicators optimized for
pandas DataFrames. All calculations work on preprocessed OHLCV data
(daily/intraday) from data providers.
"""

from typing import Optional
import pandas as pd
import numpy as np


def calculate_kdj(
    df: pd.DataFrame,
    period: int = 9,
    k_smooth: int = 3,
    d_smooth: int = 3,
) -> pd.DataFrame:
    """
    Calculate KDJ (Stochastic) indicator from OHLCV data.
    
    KDJ (Stochastic Oscillator) measures momentum and identifies
    overbought/oversold conditions. J line is sensitive to reversals.
    
    Formula:
        RSV = (Close - Lowest(Low, period)) / (Highest(High, period) - Lowest(Low, period)) * 100
        K = SMA(RSV, k_smooth)
        D = SMA(K, d_smooth)
        J = 3*K - 2*D
    
    Args:
        df: DataFrame with 'high', 'low', 'close' columns
        period: Lookback period for min/max (default 9, commonly 14)
        k_smooth: SMA smoothing for K line (default 3)
        d_smooth: SMA smoothing for D line (default 3)
    
    Returns:
        DataFrame with columns:
            - kdj_k: K line (main line, 0-100)
            - kdj_d: D line (signal line, 0-100)
            - kdj_j: J line (sensitive oscillator, 0-300)
            - j_minus_d: J - D divergence (indicates momentum)
            - j_position_relative_d: (J - 50) / (D - 50) ratio
    
    Raises:
        ValueError: If required columns missing or invalid parameters
    
    Examples:
        >>> df = pd.read_csv('CRWD_daily.csv')  # Must have high, low, close
        >>> kdj = calculate_kdj(df, period=9)
        >>> print(kdj[['kdj_k', 'kdj_d', 'kdj_j']].tail())
        
        >>> # Bullish divergence: J > D and rising
        >>> bullish = (kdj['kdj_j'] > kdj['kdj_d']) & (kdj['j_minus_d'] > 0)
    """
    
    # Validate input
    required = {'high', 'low', 'close'}
    if not required.issubset(df.columns):
        missing = required - set(df.columns)
        raise ValueError(f"DataFrame missing required columns: {missing}")
    
    if period < 2:
        raise ValueError(f"period must be >= 2, got {period}")
    if k_smooth < 1 or d_smooth < 1:
        raise ValueError(f"k_smooth and d_smooth must be >= 1")
    
    # Calculate RSV (Raw Stochastic Value)
    high_period = df['high'].rolling(window=period).max()
    low_period = df['low'].rolling(window=period).min()
    
    range_period = high_period - low_period
    rsv = np.where(
        range_period == 0,
        50,  # Neutral value if no range
        (df['close'] - low_period) / range_period * 100
    )
    
    rsv = pd.Series(rsv, index=df.index)
    
    # Calculate K line (exponential or SMA)
    kdj_k = rsv.rolling(window=k_smooth).mean()
    
    # Calculate D line (SMA of K)
    kdj_d = kdj_k.rolling(window=d_smooth).mean()
    
    # Calculate J line (3*K - 2*D)
    kdj_j = 3 * kdj_k - 2 * kdj_d
    
    # Calculate derived metrics
    j_minus_d = kdj_j - kdj_d
    
    # J position relative to D (ratio for divergence strength)
    j_position_relative_d = np.where(
        kdj_d != 0,
        (kdj_j - 50) / (kdj_d - 50 + 1e-8),  # Add epsilon to avoid division by zero
        np.nan
    )
    
    # Build result DataFrame
    result = pd.DataFrame(
        {
            'kdj_k': kdj_k,
            'kdj_d': kdj_d,
            'kdj_j': kdj_j,
            'j_minus_d': j_minus_d,
            'j_position_relative_d': j_position_relative_d,
        },
        index=df.index
    )
    
    return result


def calculate_rsi(
    df: pd.DataFrame,
    period: int = 14,
    column: str = 'close'
) -> pd.Series:
    """
    Calculate RSI (Relative Strength Index) for comparison/legacy support.
    
    Args:
        df: DataFrame with OHLCV data
        period: Lookback period (default 14)
        column: Column to calculate RSI on (default 'close')
    
    Returns:
        Series with RSI values (0-100)
    """
    if column not in df.columns:
        raise ValueError(f"Column '{column}' not found in DataFrame")
    
    delta = df[column].diff()
    gain = np.where(delta > 0, delta, 0)
    loss = np.where(delta < 0, -delta, 0)
    
    avg_gain = pd.Series(gain, index=df.index).rolling(window=period).mean()
    avg_loss = pd.Series(loss, index=df.index).rolling(window=period).mean()
    
    rs = avg_gain / (avg_loss + 1e-8)
    rsi = 100 - (100 / (1 + rs))
    
    return rsi


def calculate_macd(
    df: pd.DataFrame,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
    column: str = 'close'
) -> pd.DataFrame:
    """
    Calculate MACD (Moving Average Convergence Divergence).
    
    Args:
        df: DataFrame with OHLCV data
        fast: Fast EMA period (default 12)
        slow: Slow EMA period (default 26)
        signal: Signal line EMA period (default 9)
        column: Column to calculate on (default 'close')
    
    Returns:
        DataFrame with MACD, signal, histogram
    """
    ema_fast = df[column].ewm(span=fast).mean()
    ema_slow = df[column].ewm(span=slow).mean()
    
    macd = ema_fast - ema_slow
    signal_line = macd.ewm(span=signal).mean()
    histogram = macd - signal_line
    
    return pd.DataFrame(
        {
            'macd': macd,
            'macd_signal': signal_line,
            'macd_histogram': histogram,
        },
        index=df.index
    )


def calculate_bollinger_bands(
    df: pd.DataFrame,
    period: int = 20,
    num_std: float = 2.0,
    column: str = 'close'
) -> pd.DataFrame:
    """
    Calculate Bollinger Bands.
    
    Args:
        df: DataFrame with OHLCV data
        period: SMA period (default 20)
        num_std: Number of standard deviations (default 2.0)
        column: Column to calculate on (default 'close')
    
    Returns:
        DataFrame with upper, middle, lower bands and position
    """
    sma = df[column].rolling(window=period).mean()
    std = df[column].rolling(window=period).std()
    
    upper = sma + (num_std * std)
    lower = sma - (num_std * std)
    
    # Position: -1 (at lower), 0 (at middle), 1 (at upper)
    position = np.where(
        std != 0,
        (df[column] - sma) / (num_std * std),
        np.nan
    )
    
    return pd.DataFrame(
        {
            'bb_upper': upper,
            'bb_middle': sma,
            'bb_lower': lower,
            'bb_position': position,
        },
        index=df.index
    )


def detect_kdj_signals(
    kdj_df: pd.DataFrame,
    k_threshold: float = 20,
    d_threshold: float = 80
) -> pd.DataFrame:
    """
    Generate trading signals based on KDJ indicators.
    
    Args:
        kdj_df: Output from calculate_kdj()
        k_threshold: Oversold threshold for K line (default 20)
        d_threshold: Overbought threshold for D line (default 80)
    
    Returns:
        DataFrame with signal columns:
            - oversold: 1 if K < k_threshold (buy signal)
            - overbought: 1 if D > d_threshold (sell signal)
            - j_divergence: 1 if J leading D upward (bullish)
            - j_convergence: 1 if J leading D downward (bearish)
    """
    signals = pd.DataFrame(index=kdj_df.index)
    
    # Oversold/Overbought
    signals['oversold'] = (kdj_df['kdj_k'] < k_threshold).astype(int)
    signals['overbought'] = (kdj_df['kdj_d'] > d_threshold).astype(int)
    
    # J divergence (bullish: J > D and rising)
    j_above_d = kdj_df['kdj_j'] > kdj_df['kdj_d']
    j_rising = kdj_df['j_minus_d'] > kdj_df['j_minus_d'].shift(1)
    signals['j_divergence'] = (j_above_d & j_rising).astype(int)
    
    # J convergence (bearish: J < D and falling)
    j_below_d = kdj_df['kdj_j'] < kdj_df['kdj_d']
    j_falling = kdj_df['j_minus_d'] < kdj_df['j_minus_d'].shift(1)
    signals['j_convergence'] = (j_below_d & j_falling).astype(int)
    
    return signals


def create_kdj_feature_set(
    df: pd.DataFrame,
    kdj_periods: Optional[list] = None,
    include_signals: bool = True
) -> pd.DataFrame:
    """
    Create comprehensive KDJ feature set with multiple periods.
    
    This is useful for models that benefit from multi-scale analysis.
    
    Args:
        df: DataFrame with OHLCV data
        kdj_periods: List of periods to calculate (default [9, 14])
        include_signals: Whether to include signal features (default True)
    
    Returns:
        DataFrame with all KDJ features at different periods
    
    Examples:
        >>> df = pd.read_csv('CRWD_daily.csv')
        >>> features = create_kdj_feature_set(df, kdj_periods=[9, 14])
        >>> print(features.columns)
        # kdj_9_k, kdj_9_d, kdj_9_j, kdj_14_k, kdj_14_d, kdj_14_j, ...
    """
    if kdj_periods is None:
        kdj_periods = [9, 14]
    
    features = pd.DataFrame(index=df.index)
    
    for period in kdj_periods:
        kdj = calculate_kdj(df, period=period)
        features[f'kdj_{period}_k'] = kdj['kdj_k']
        features[f'kdj_{period}_d'] = kdj['kdj_d']
        features[f'kdj_{period}_j'] = kdj['kdj_j']
        features[f'j_minus_d_{period}'] = kdj['j_minus_d']
        
        if include_signals:
            signals = detect_kdj_signals(kdj)
            features[f'kdj_{period}_oversold'] = signals['oversold']
            features[f'kdj_{period}_overbought'] = signals['overbought']
            features[f'kdj_{period}_j_divergence'] = signals['j_divergence']
    
    return features


# Utility functions for feature engineering pipeline

def validate_ohlcv_data(df: pd.DataFrame) -> bool:
    """Check if DataFrame has required OHLCV columns."""
    required = {'open', 'high', 'low', 'close'}
    return required.issubset(df.columns)


def ensure_numeric_columns(df: pd.DataFrame, columns: list) -> pd.DataFrame:
    """Ensure specified columns are numeric, converting if needed."""
    df = df.copy()
    for col in columns:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    return df
