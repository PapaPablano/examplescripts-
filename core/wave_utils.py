"""Utility functions for wave pattern recognition.

This module provides helper functions for wave detection, feature extraction,
and pattern analysis that are used across the wave recognition system.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from scipy import signal
from scipy.stats import linregress

from .wave_models import Wave, WaveDirection, PeakTrough, VolumeTrend

logger = logging.getLogger(__name__)


def calculate_prominence_threshold(prices: pd.Series, percentile: float = 0.02) -> float:
    """Calculate prominence threshold based on price range.
    
    Args:
        prices: Price series
        percentile: Percentile of price range to use as threshold
        
    Returns:
        Prominence threshold value
    """
    price_range = prices.max() - prices.min()
    return price_range * percentile


def smooth_prices(prices: pd.Series, window: int = 3) -> pd.Series:
    """Apply simple moving average smoothing to reduce noise.
    
    Args:
        prices: Price series
        window: Smoothing window size
        
    Returns:
        Smoothed price series
    """
    return prices.rolling(window=window, center=True).mean().bfill().ffill()


def detect_peaks_and_troughs(
    prices: pd.Series, 
    prominence: Optional[float] = None,
    distance: int = 4,
    smooth: bool = True
) -> List[PeakTrough]:
    """Detect peaks and troughs in price data.
    
    Args:
        prices: Price series with datetime index
        prominence: Minimum prominence for peaks/troughs
        distance: Minimum distance between peaks/troughs
        smooth: Whether to smooth prices before detection
        
    Returns:
        List of PeakTrough objects
    """
    if len(prices) < 10:
        logger.warning("Insufficient data for peak/trough detection")
        return []
    
    # Smooth prices if requested
    if smooth:
        prices = smooth_prices(prices)
    
    # Calculate prominence threshold if not provided
    if prominence is None:
        prominence = calculate_prominence_threshold(prices)
    
    # Detect peaks
    peak_indices, peak_properties = signal.find_peaks(
        prices.values,
        prominence=prominence,
        distance=distance
    )
    
    # Detect troughs (inverted peaks)
    trough_indices, trough_properties = signal.find_peaks(
        -prices.values,
        prominence=prominence,
        distance=distance
    )
    
    # Create PeakTrough objects
    peaks_troughs = []
    
    for idx in peak_indices:
        peaks_troughs.append(PeakTrough(
            timestamp=prices.index[idx],
            price=prices.iloc[idx],
            type='peak',
            prominence=peak_properties['prominences'][list(peak_indices).index(idx)]
        ))
    
    for idx in trough_indices:
        peaks_troughs.append(PeakTrough(
            timestamp=prices.index[idx],
            price=prices.iloc[idx],
            type='trough',
            prominence=trough_properties['prominences'][list(trough_indices).index(idx)]
        ))
    
    # Sort by timestamp
    peaks_troughs.sort(key=lambda x: x.timestamp)
    
    logger.info(f"Detected {len(peaks_troughs)} peaks and troughs")
    return peaks_troughs


def determine_wave_direction(
    start_price: float,
    end_price: float,
    peak_price: float,
    trough_price: float,
    threshold: float = 0.01
) -> WaveDirection:
    """Determine wave direction based on price movements.
    
    Args:
        start_price: Wave start price
        end_price: Wave end price
        peak_price: Wave peak price
        trough_price: Wave trough price
        threshold: Minimum change threshold for direction classification
        
    Returns:
        Wave direction classification
    """
    net_change = end_price - start_price
    net_change_pct = abs(net_change) / start_price if start_price > 0 else 0
    
    if net_change_pct < threshold:
        return WaveDirection.SIDEWAYS
    elif net_change > 0:
        return WaveDirection.UP
    else:
        return WaveDirection.DOWN


def calculate_momentum(
    start_price: float,
    end_price: float,
    duration_hours: int
) -> float:
    """Calculate wave momentum (price change per hour).
    
    Args:
        start_price: Wave start price
        end_price: Wave end price
        duration_hours: Wave duration in hours
        
    Returns:
        Momentum value (price change per hour)
    """
    if duration_hours <= 0:
        return 0.0
    
    return (end_price - start_price) / duration_hours


def extract_volume_profile(
    df: pd.DataFrame,
    start_time: datetime,
    end_time: datetime
) -> Dict[datetime, float]:
    """Extract volume data for a specific time period.
    
    Args:
        df: DataFrame with datetime index and volume column
        start_time: Start of time period
        end_time: End of time period
        
    Returns:
        Dictionary mapping timestamps to volume
    """
    mask = (df.index >= start_time) & (df.index <= end_time)
    volume_data = df.loc[mask, 'volume']
    
    return {timestamp: volume for timestamp, volume in volume_data.items()}


def calculate_volume_trend(volume_profile: Dict[datetime, float]) -> VolumeTrend:
    """Calculate volume trend from volume profile.
    
    Args:
        volume_profile: Dictionary of timestamp to volume
        
    Returns:
        Volume trend classification
    """
    if len(volume_profile) < 2:
        return VolumeTrend.STABLE
    
    volumes = list(volume_profile.values())
    timestamps = list(volume_profile.keys())
    
    # Calculate linear regression slope
    x = np.arange(len(volumes))
    slope, _, _, _, _ = linregress(x, volumes)
    
    # Classify trend based on slope
    if slope > 0.1:
        return VolumeTrend.INCREASING
    elif slope < -0.1:
        return VolumeTrend.DECREASING
    else:
        return VolumeTrend.STABLE


def calculate_vwap(
    df: pd.DataFrame,
    start_time: datetime,
    end_time: datetime
) -> float:
    """Calculate Volume Weighted Average Price for a time period.
    
    Args:
        df: DataFrame with OHLCV data
        start_time: Start of time period
        end_time: End of time period
        
    Returns:
        VWAP value
    """
    mask = (df.index >= start_time) & (df.index <= end_time)
    period_data = df.loc[mask]
    
    if period_data.empty:
        return 0.0
    
    # Calculate typical price (HLC/3)
    typical_price = (period_data['high'] + period_data['low'] + period_data['close']) / 3
    
    # Calculate VWAP
    volume = period_data['volume']
    vwap = (typical_price * volume).sum() / volume.sum()
    
    return vwap if not pd.isna(vwap) else 0.0


def calculate_obv_change(
    df: pd.DataFrame,
    start_time: datetime,
    end_time: datetime
) -> float:
    """Calculate On-Balance Volume change for a time period.
    
    Args:
        df: DataFrame with OHLCV data
        start_time: Start of time period
        end_time: End of time period
        
    Returns:
        OBV change value
    """
    mask = (df.index >= start_time) & (df.index <= end_time)
    period_data = df.loc[mask]
    
    if len(period_data) < 2:
        return 0.0
    
    # Calculate price changes
    price_changes = period_data['close'].diff()
    volumes = period_data['volume']
    
    # Calculate OBV
    obv = np.where(
        price_changes > 0, volumes,
        np.where(price_changes < 0, -volumes, 0)
    )
    
    return obv.sum()


def normalize_features(features: Dict[str, float]) -> Dict[str, float]:
    """Normalize feature values to 0-1 range.
    
    Args:
        features: Dictionary of feature names to values
        
    Returns:
        Normalized features dictionary
    """
    normalized = {}
    
    for name, value in features.items():
        if pd.isna(value) or (isinstance(value, (int, float)) and np.isinf(value)):
            normalized[name] = 0.0
        else:
            # Simple min-max normalization (assumes reasonable ranges)
            if 'ratio' in name.lower() or 'pct' in name.lower():
                # Percentage features: clip to 0-1
                normalized[name] = max(0.0, min(1.0, value))
            elif 'duration' in name.lower():
                # Duration features: normalize by max reasonable duration (30 days)
                normalized[name] = max(0.0, min(1.0, value / (30 * 24)))
            elif 'amplitude' in name.lower():
                # Amplitude features: normalize by max reasonable amplitude (50%)
                normalized[name] = max(0.0, min(1.0, value))
            else:
                # Other features: use as-is if already in reasonable range
                normalized[name] = value
    
    return normalized


def validate_wave_data(wave: Wave) -> bool:
    """Validate wave data for consistency.
    
    Args:
        wave: Wave object to validate
        
    Returns:
        True if wave is valid, False otherwise
    """
    try:
        # Check basic constraints
        if wave.start_time >= wave.end_time:
            return False
        
        if wave.peak_price < wave.trough_price:
            return False
        
        if wave.duration_hours <= 0:
            return False
        
        # Check amplitude consistency
        expected_amplitude = wave.peak_price - wave.trough_price
        if abs(wave.amplitude - expected_amplitude) > 1e-6:
            return False
        
        # Check momentum consistency
        expected_momentum = (wave.end_price - wave.start_price) / wave.duration_hours
        if abs(wave.momentum - expected_momentum) > 1e-6:
            return False
        
        return True
        
    except Exception as e:
        logger.warning(f"Wave validation error: {e}")
        return False


def create_wave_summary(waves: List[Wave]) -> Dict[str, any]:
    """Create summary statistics for a list of waves.
    
    Args:
        waves: List of Wave objects
        
    Returns:
        Summary statistics dictionary
    """
    if not waves:
        return {}
    
    amplitudes = [wave.amplitude for wave in waves]
    durations = [wave.duration_hours for wave in waves]
    momentums = [wave.momentum for wave in waves]
    
    directions = [wave.direction.value for wave in waves]
    direction_counts = {d: directions.count(d) for d in set(directions)}
    
    return {
        'total_waves': len(waves),
        'avg_amplitude': np.mean(amplitudes),
        'max_amplitude': np.max(amplitudes),
        'min_amplitude': np.min(amplitudes),
        'avg_duration_hours': np.mean(durations),
        'max_duration_hours': np.max(durations),
        'min_duration_hours': np.min(durations),
        'avg_momentum': np.mean(momentums),
        'max_momentum': np.max(momentums),
        'min_momentum': np.min(momentums),
        'direction_distribution': direction_counts,
        'complete_waves': sum(1 for wave in waves if wave.is_complete)
    }
