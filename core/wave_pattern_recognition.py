"""Wave Pattern Recognition System - Phase 1

This module implements the core wave pattern recognition engine that identifies
and measures wave patterns in 4-hour stock price data using scipy signal processing.

Key Components:
- WaveDetector: Detects peaks/troughs and identifies wave patterns
- WaveFeatureExtractor: Extracts temporal, price, and volume features
- PatternMatcher: Finds similar patterns using DTW similarity
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy import signal

from .wave_models import Wave, WaveDirection, PeakTrough, WavePattern, VolumeTrend
from .wave_utils import (
    detect_peaks_and_troughs,
    determine_wave_direction,
    calculate_momentum,
    extract_volume_profile,
    calculate_volume_trend,
    calculate_vwap,
    calculate_obv_change,
    normalize_features,
    validate_wave_data,
    create_wave_summary
)

logger = logging.getLogger(__name__)


class WaveDetector:
    """Detects and identifies wave patterns in price data.
    
    This class implements the core wave detection algorithm using scipy signal
    processing to identify peaks and troughs, then groups them into complete
    wave patterns.
    """
    
    def __init__(
        self,
        timeframe: str = '4h',
        prominence: Optional[float] = None,
        distance: int = 4,
        min_wave_duration: int = 8,  # Minimum 2 4h candles
        max_wave_duration: int = 240,  # Maximum 60 4h candles (10 days)
        smooth_prices: bool = True
    ):
        """Initialize wave detector with parameters.
        
        Args:
            timeframe: Timeframe for adaptive prominence ('10min', '1h', '4h', etc.)
            prominence: Minimum prominence for peak/trough detection (None = auto)
            distance: Minimum distance between peaks/troughs
            min_wave_duration: Minimum wave duration in hours
            max_wave_duration: Maximum wave duration in hours
            smooth_prices: Whether to smooth prices before detection
        """
        self.timeframe = timeframe
        self.prominence = prominence or self._get_default_prominence()
        self.distance = distance
        self.min_wave_duration = min_wave_duration
        self.max_wave_duration = max_wave_duration
        self.smooth_prices = smooth_prices
        
        logger.info(f"WaveDetector initialized with timeframe={timeframe}, "
                   f"prominence={self.prominence}, distance={distance}, min_duration={min_wave_duration}h")
    
    def _get_default_prominence(self) -> float:
        """
        Timeframe-specific prominence:
        - 10min: Catch micro-trends (0.5% moves)
        - 1h: Catch hourly swings (1.0% moves)
        - 4h: Catch major waves (1.5% moves)
        - 1d: Catch daily trends (2.0% moves)
        """
        return {
            '1min': 0.003,   # 0.3% (tick-level, very sensitive)
            '5min': 0.004,   # 0.4%
            '10min': 0.005,  # 0.5% ← KEY: Micro-waves
            '15min': 0.007,  # 0.7%
            '30min': 0.008,  # 0.8%
            '1h': 0.010,     # 1.0% ← KEY: Hourly waves
            '4h': 0.015,     # 1.5% ← KEY: Major waves
            '1d': 0.020,     # 2.0%
        }.get(self.timeframe, 0.015)
    
    def detect_peaks_troughs(
        self, 
        prices: pd.Series, 
        prominence: Optional[float] = None
    ) -> pd.DataFrame:
        """Detect peaks and troughs in price data.
        
        Args:
            prices: Price series with datetime index
            prominence: Override default prominence threshold
            
        Returns:
            DataFrame with columns [timestamp, price, type, prominence]
        """
        if len(prices) < 10:
            logger.warning("Insufficient data for peak/trough detection")
            return pd.DataFrame(columns=['timestamp', 'price', 'type', 'prominence'])
        
        # Use provided prominence or default
        prominence_threshold = prominence or self.prominence
        
        # Detect peaks and troughs
        peaks_troughs = detect_peaks_and_troughs(
            prices=prices,
            prominence=prominence_threshold,
            distance=self.distance,
            smooth=self.smooth_prices
        )
        
        # Convert to DataFrame
        data = []
        for pt in peaks_troughs:
            data.append({
                'timestamp': pt.timestamp,
                'price': pt.price,
                'type': pt.type,
                'prominence': pt.prominence
            })
        
        df = pd.DataFrame(data)
        logger.info(f"Detected {len(df)} peaks and troughs")
        
        return df
    
    def identify_waves(
        self, 
        peaks_troughs: pd.DataFrame,
        prices: pd.Series
    ) -> List[Wave]:
        """Identify complete wave patterns from peaks and troughs.
        
        Args:
            peaks_troughs: DataFrame from detect_peaks_troughs
            prices: Original price series for volume data
            
        Returns:
            List of complete Wave objects
        """
        if peaks_troughs.empty:
            logger.warning("No peaks/troughs provided for wave identification")
            return []
        
        waves = []
        peaks_troughs = peaks_troughs.sort_values('timestamp').reset_index(drop=True)
        
        # Group consecutive peaks/troughs into waves
        i = 0
        while i < len(peaks_troughs) - 2:
            current = peaks_troughs.iloc[i]
            
            # Look for the next two points to form a complete wave
            if i + 2 < len(peaks_troughs):
                next_point = peaks_troughs.iloc[i + 1]
                end_point = peaks_troughs.iloc[i + 2]
                
                logger.debug(f"Trying wave pattern: {current['type']} -> {next_point['type']} -> {end_point['type']}")
                
                # Check if we have a valid wave pattern
                wave = self._create_wave_from_points(
                    current, next_point, end_point, prices
                )
                
                if wave:
                    if self._is_valid_wave(wave):
                        logger.debug(f"Valid wave found: {wave.direction.value} wave from {wave.start_time} to {wave.end_time}")
                        waves.append(wave)
                        i += 2  # Skip the middle point as it's used
                    else:
                        logger.debug(f"Wave created but failed validation: duration={wave.duration_hours}, amplitude={wave.amplitude}")
                        i += 1  # Try next starting point
                else:
                    logger.debug(f"Failed to create wave from pattern")
                    i += 1  # Try next starting point
            else:
                break
        
        logger.info(f"Identified {len(waves)} complete waves")
        return waves
    
    def _create_wave_from_points(
        self,
        start: pd.Series,
        middle: pd.Series,
        end: pd.Series,
        prices: pd.Series
    ) -> Optional[Wave]:
        """Create a wave from three consecutive points.
        
        Args:
            start: Starting point (peak or trough)
            middle: Middle point (opposite of start)
            end: Ending point (same type as start)
            prices: Price series for additional data
            
        Returns:
            Wave object or None if invalid
        """
        try:
            # Convert Series to dict for easier access
            start_dict = start.to_dict()
            middle_dict = middle.to_dict()
            end_dict = end.to_dict()
            
            # Determine wave structure
            if start_dict['type'] == 'trough' and middle_dict['type'] == 'peak' and end_dict['type'] == 'trough':
                # Up wave: trough -> peak -> trough
                start_price = start_dict['price']
                end_price = end_dict['price']
                peak_price = middle_dict['price']
                trough_price = min(start_dict['price'], end_dict['price'])
            elif start_dict['type'] == 'peak' and middle_dict['type'] == 'trough' and end_dict['type'] == 'peak':
                # Down wave: peak -> trough -> peak
                start_price = start_dict['price']
                end_price = end_dict['price']
                peak_price = max(start_dict['price'], end_dict['price'])
                trough_price = middle_dict['price']
            else:
                # Invalid pattern
                return None
            
            # Calculate wave properties
            start_time = start_dict['timestamp']
            end_time = end_dict['timestamp']
            
            # Handle both datetime and timestamp objects
            if hasattr(end_time, 'total_seconds'):
                duration_hours = int((end_time - start_time).total_seconds() / 3600)
            else:
                # Fallback for numeric timestamps or Timedelta objects
                time_diff = end_time - start_time
                if hasattr(time_diff, 'total_seconds'):
                    duration_hours = int(time_diff.total_seconds() / 3600)
                else:
                    duration_hours = int(time_diff / 3600)
            
            amplitude = peak_price - trough_price
            direction = determine_wave_direction(
                start_price, end_price, peak_price, trough_price
            )
            momentum = calculate_momentum(start_price, end_price, duration_hours)
            
            # Extract volume profile
            volume_profile = extract_volume_profile(prices, start_time, end_time)
            
            # Create wave object
            wave = Wave(
                start_time=start_time,
                end_time=end_time,
                start_price=start_price,
                end_price=end_price,
                peak_price=peak_price,
                trough_price=trough_price,
                duration_hours=duration_hours,
                amplitude=amplitude,
                direction=direction,
                momentum=momentum,
                timeframe=self.timeframe,  # Pass timeframe for validation
                volume_profile=volume_profile
            )
            
            return wave
            
        except Exception as e:
            logger.warning(f"Error creating wave: {e}")
            import traceback
            logger.debug(f"Full traceback: {traceback.format_exc()}")
            return None
    
    def _is_valid_wave(self, wave: Wave) -> bool:
        """Check if wave meets validity criteria.
        
        Args:
            wave: Wave object to validate
            
        Returns:
            True if wave is valid
        """
        # Check duration constraints
        if wave.duration_hours < self.min_wave_duration:
            logger.debug(f"Wave duration too short: {wave.duration_hours} < {self.min_wave_duration}")
            return False
        
        if wave.duration_hours > self.max_wave_duration:
            logger.debug(f"Wave duration too long: {wave.duration_hours} > {self.max_wave_duration}")
            return False
        
        # Check amplitude (must be significant)
        if wave.amplitude <= 0:
            logger.debug(f"Wave amplitude too small: {wave.amplitude}")
            return False
        
        # Check that wave is complete
        if not wave.is_complete:
            logger.debug(f"Wave not complete: peak={wave.peak_price}, trough={wave.trough_price}, start={wave.start_price}, end={wave.end_price}")
            return False
        
        # Validate wave data
        if not validate_wave_data(wave):
            logger.debug(f"Wave data validation failed")
            return False
        
        return True
    
    def detect_waves(
        self, 
        prices: pd.Series,
        prominence: Optional[float] = None,
        ohlcv_data: Optional[pd.DataFrame] = None,
        min_quality: float = 0.0
    ) -> List[Wave]:
        """Complete wave detection pipeline.
        
        Args:
            prices: Price series with datetime index
            prominence: Override default prominence threshold
            ohlcv_data: Optional OHLCV DataFrame for volume extraction
            
        Returns:
            List of detected Wave objects
        """
        logger.info("Starting wave detection pipeline")
        
        # Detect peaks and troughs
        peaks_troughs_df = self.detect_peaks_troughs(prices, prominence)
        
        if peaks_troughs_df.empty:
            logger.warning("No peaks/troughs detected")
            return []
        
        # Use OHLCV data if provided, otherwise create minimal DataFrame
        if ohlcv_data is not None:
            data_for_waves = ohlcv_data
        else:
            data_for_waves = pd.DataFrame({'close': prices, 'volume': 1000}, index=prices.index)
        
        # Identify waves
        waves = self.identify_waves(peaks_troughs_df, data_for_waves)

        # Filter and validate waves
        valid_waves = [w for w in waves if self._is_valid_wave(w)]
        
        # Apply quality filter if requested
        if min_quality and min_quality > 0:
            valid_waves = [w for w in valid_waves if getattr(w, 'quality_score', 0.0) >= min_quality]
        
        logger.info(f"Wave detection complete: {len(valid_waves)} valid waves found")
        
        return valid_waves


class WaveFeatureExtractor:
    """Extracts features from wave patterns for ML models.
    
    This class provides methods to extract temporal, price, and volume features
    from wave objects for use in machine learning models.
    """
    
    def __init__(self):
        """Initialize feature extractor."""
        logger.info("WaveFeatureExtractor initialized")
    
    def extract_temporal_features(self, wave: Wave) -> Dict[str, float]:
        """Extract temporal features from wave.
        
        Args:
            wave: Wave object
            
        Returns:
            Dictionary of temporal features
        """
        features = {
            'duration_4h_candles': wave.duration_4h_candles,
            'duration_hours': float(wave.duration_hours),
            'duration_days': wave.duration_hours / 24.0,
            'is_short_term': 1.0 if wave.duration_hours < 24 else 0.0,
            'is_medium_term': 1.0 if 24 <= wave.duration_hours < 120 else 0.0,
            'is_long_term': 1.0 if wave.duration_hours >= 120 else 0.0
        }
        
        return features
    
    def extract_price_features(
        self, 
        wave: Wave, 
        df: pd.DataFrame
    ) -> Dict[str, float]:
        """Extract price-based features from wave.
        
        Args:
            wave: Wave object
            df: DataFrame with OHLCV data
            
        Returns:
            Dictionary of price features
        """
        # Get price data for wave period
        mask = (df.index >= wave.start_time) & (df.index <= wave.end_time)
        wave_data = df.loc[mask]
        
        if wave_data.empty:
            return {}
        
        # Basic price features
        features = {
            'amplitude': wave.amplitude,
            'amplitude_normalized': wave.amplitude_normalized,
            'price_change': wave.end_price - wave.start_price,
            'price_change_pct': (wave.end_price - wave.start_price) / wave.start_price * 100,
            'peak_trough_ratio': wave.peak_price / wave.trough_price if wave.trough_price > 0 else 0,
            'momentum': wave.momentum,
            'momentum_abs': abs(wave.momentum)
        }
        
        # Volatility features
        if len(wave_data) > 1:
            returns = wave_data['close'].pct_change().dropna()
            features.update({
                'volatility': returns.std() * 100,
                'volatility_annualized': returns.std() * np.sqrt(365 * 24 / 4) * 100,
                'max_drawdown': (wave_data['close'] / wave_data['close'].cummax() - 1).min() * 100,
                'price_range': (wave_data['high'].max() - wave_data['low'].min()) / wave_data['close'].mean() * 100
            })
        
        # Technical indicators
        try:
            # RSI calculation
            if len(wave_data) >= 14:
                delta = wave_data['close'].diff()
                gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
                loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
                rs = gain / loss
                rsi = 100 - (100 / (1 + rs))
                features['rsi_end'] = rsi.iloc[-1] if not rsi.empty else 50.0
            else:
                features['rsi_end'] = 50.0
            
            # MACD calculation
            if len(wave_data) >= 26:
                exp1 = wave_data['close'].ewm(span=12).mean()
                exp2 = wave_data['close'].ewm(span=26).mean()
                macd = exp1 - exp2
                features['macd_end'] = macd.iloc[-1] if not macd.empty else 0.0
            else:
                features['macd_end'] = 0.0
                
        except Exception as e:
            logger.warning(f"Error calculating technical indicators: {e}")
            features.update({'rsi_end': 50.0, 'macd_end': 0.0})
        
        return features
    
    def extract_volume_features(
        self, 
        wave: Wave, 
        df: pd.DataFrame
    ) -> Dict[str, float]:
        """Extract volume-based features from wave.
        
        Args:
            wave: Wave object
            df: DataFrame with OHLCV data
            
        Returns:
            Dictionary of volume features
        """
        if not wave.volume_profile:
            return {}
        
        volumes = list(wave.volume_profile.values())
        timestamps = list(wave.volume_profile.keys())
        
        # Basic volume features
        features = {
            'avg_volume': np.mean(volumes),
            'max_volume': np.max(volumes),
            'min_volume': np.min(volumes),
            'volume_std': np.std(volumes),
            'volume_trend': calculate_volume_trend(wave.volume_profile).value
        }
        
        # Volume trend classification
        volume_trend = calculate_volume_trend(wave.volume_profile)
        features.update({
            'volume_increasing': 1.0 if volume_trend == VolumeTrend.INCREASING else 0.0,
            'volume_decreasing': 1.0 if volume_trend == VolumeTrend.DECREASING else 0.0,
            'volume_stable': 1.0 if volume_trend == VolumeTrend.STABLE else 0.0
        })
        
        # VWAP and OBV
        try:
            features['vwap'] = calculate_vwap(df, wave.start_time, wave.end_time)
            features['obv_change'] = calculate_obv_change(df, wave.start_time, wave.end_time)
        except Exception as e:
            logger.warning(f"Error calculating VWAP/OBV: {e}")
            features.update({'vwap': 0.0, 'obv_change': 0.0})
        
        return features
    
    def extract_all_features(
        self, 
        wave: Wave, 
        df: pd.DataFrame
    ) -> Dict[str, float]:
        """Extract all features from wave.
        
        Args:
            wave: Wave object
            df: DataFrame with OHLCV data
            
        Returns:
            Dictionary of all features
        """
        features = {}
        
        # Extract different feature types
        features.update(self.extract_temporal_features(wave))
        features.update(self.extract_price_features(wave, df))
        features.update(self.extract_volume_features(wave, df))
        
        # Add wave direction as feature
        features['direction_up'] = 1.0 if wave.direction == WaveDirection.UP else 0.0
        features['direction_down'] = 1.0 if wave.direction == WaveDirection.DOWN else 0.0
        features['direction_sideways'] = 1.0 if wave.direction == WaveDirection.SIDEWAYS else 0.0
        
        # Normalize features
        normalized_features = normalize_features(features)
        
        # Store in wave object
        wave.features = normalized_features
        
        return normalized_features


class PatternMatcher:
    """Matches wave patterns using Dynamic Time Warping similarity.
    
    This class provides methods to find similar wave patterns in historical
    data using DTW distance calculations.
    """
    
    def __init__(self):
        """Initialize pattern matcher."""
        try:
            from dtaidistance import dtw
            self.dtw = dtw
            self.dtw_available = True
            logger.info("PatternMatcher initialized with DTW support")
        except ImportError:
            self.dtw = None
            self.dtw_available = False
            logger.warning("DTW not available, using simple similarity")
    
    def calculate_similarity(
        self, 
        wave1: Wave, 
        wave2: Wave
    ) -> float:
        """Calculate similarity between two waves using DTW.
        
        Args:
            wave1: First wave
            wave2: Second wave
            
        Returns:
            Similarity score between 0 and 1 (1 = identical)
        """
        if not self.dtw_available:
            return self._calculate_simple_similarity(wave1, wave2)
        
        try:
            # Create price sequences for comparison
            seq1 = self._create_price_sequence(wave1)
            seq2 = self._create_price_sequence(wave2)
            
            if len(seq1) < 2 or len(seq2) < 2:
                return 0.0
            
            # Calculate DTW distance
            distance = self.dtw.distance(seq1, seq2)
            
            # Normalize distance to similarity score
            max_distance = max(len(seq1), len(seq2)) * 0.1  # Rough normalization
            similarity = max(0.0, 1.0 - (distance / max_distance))
            
            return min(1.0, similarity)
            
        except Exception as e:
            logger.warning(f"Error calculating DTW similarity: {e}")
            return self._calculate_simple_similarity(wave1, wave2)
    
    def _create_price_sequence(self, wave: Wave) -> List[float]:
        """Create normalized price sequence for DTW comparison.
        
        Args:
            wave: Wave object
            
        Returns:
            Normalized price sequence
        """
        # Create a simple price sequence based on wave properties
        # This is a simplified approach - in practice, you'd use actual price data
        duration = wave.duration_hours
        price_range = wave.peak_price - wave.trough_price
        
        # Create normalized sequence
        sequence = []
        for i in range(max(2, duration // 4)):  # At least 2 points
            # Simple linear interpolation for demonstration
            progress = i / max(1, duration // 4 - 1)
            if wave.direction == WaveDirection.UP:
                price = wave.trough_price + progress * price_range
            else:
                price = wave.peak_price - progress * price_range
            sequence.append(price)
        
        return sequence
    
    def _calculate_simple_similarity(
        self, 
        wave1: Wave, 
        wave2: Wave
    ) -> float:
        """Calculate simple similarity without DTW.
        
        Args:
            wave1: First wave
            wave2: Second wave
            
        Returns:
            Similarity score between 0 and 1
        """
        # Compare basic wave properties
        duration_sim = 1.0 - abs(wave1.duration_hours - wave2.duration_hours) / max(wave1.duration_hours, wave2.duration_hours)
        amplitude_sim = 1.0 - abs(wave1.amplitude_normalized - wave2.amplitude_normalized)
        direction_sim = 1.0 if wave1.direction == wave2.direction else 0.0
        
        # Weighted average
        similarity = (duration_sim * 0.3 + amplitude_sim * 0.4 + direction_sim * 0.3)
        
        return max(0.0, min(1.0, similarity))
    
    def find_similar_patterns(
        self,
        current_wave: Wave,
        historical_waves: List[Wave],
        top_n: int = 10
    ) -> List[Tuple[Wave, float]]:
        """Find most similar patterns to current wave.
        
        Args:
            current_wave: Wave to find matches for
            historical_waves: List of historical waves to search
            top_n: Number of top matches to return
            
        Returns:
            List of (wave, similarity_score) tuples sorted by similarity
        """
        if not historical_waves:
            return []
        
        similarities = []
        
        for historical_wave in historical_waves:
            similarity = self.calculate_similarity(current_wave, historical_wave)
            similarities.append((historical_wave, similarity))
        
        # Sort by similarity (descending)
        similarities.sort(key=lambda x: x[1], reverse=True)
        
        # Return top N matches
        return similarities[:top_n]


def save_waves_to_parquet(
    waves: List[Wave], 
    symbol: str, 
    output_dir: str = "data/engineered/waves"
) -> str:
    """Save waves to Parquet file.
    
    Args:
        waves: List of Wave objects
        symbol: Stock symbol
        output_dir: Output directory
        
    Returns:
        Path to saved file
    """
    os.makedirs(output_dir, exist_ok=True)
    
    # Convert waves to DataFrame
    wave_data = []
    for wave in waves:
        wave_dict = wave.to_dict()
        # Convert complex fields to strings for Parquet compatibility
        wave_dict['volume_profile'] = str(wave_dict['volume_profile'])
        wave_dict['features'] = str(wave_dict['features'])
        wave_data.append(wave_dict)
    
    df = pd.DataFrame(wave_data)
    
    # Save to Parquet
    timestamp = datetime.now().strftime("%Y-%m-%d")
    filename = f"{symbol}_4h_waves_{timestamp}.parquet"
    filepath = os.path.join(output_dir, filename)
    
    df.to_parquet(filepath, index=False)
    logger.info(f"Saved {len(waves)} waves to {filepath}")
    
    return filepath


def load_waves_from_parquet(filepath: str) -> List[Wave]:
    """Load waves from Parquet file.
    
    Args:
        filepath: Path to Parquet file
        
    Returns:
        List of Wave objects
    """
    df = pd.read_parquet(filepath)
    
    waves = []
    for _, row in df.iterrows():
        try:
            wave_dict = row.to_dict()
            # Convert string representations back to dicts
            import ast
            if isinstance(wave_dict.get('volume_profile'), str):
                wave_dict['volume_profile'] = ast.literal_eval(wave_dict['volume_profile'])
            if isinstance(wave_dict.get('features'), str):
                wave_dict['features'] = ast.literal_eval(wave_dict['features'])
            
            wave = Wave.from_dict(wave_dict)
            waves.append(wave)
        except Exception as e:
            logger.warning(f"Error loading wave: {e}")
            continue
    
    logger.info(f"Loaded {len(waves)} waves from {filepath}")
    return waves
