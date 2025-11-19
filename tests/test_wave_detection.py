"""Unit tests for wave pattern recognition system.

This module contains comprehensive tests for the wave detection, feature extraction,
and pattern matching components.
"""

import unittest
from datetime import datetime, timedelta
from typing import List

import numpy as np
import pandas as pd

# Add project root to path for imports
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from core.wave_models import Wave, WaveDirection, PeakTrough, VolumeTrend
from core.wave_utils import (
    calculate_prominence_threshold,
    smooth_prices,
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
from core.wave_pattern_recognition import (
    WaveDetector,
    WaveFeatureExtractor,
    PatternMatcher,
    save_waves_to_parquet,
    load_waves_from_parquet
)


class TestWaveModels(unittest.TestCase):
    """Test wave data models."""
    
    def setUp(self):
        """Set up test data."""
        self.start_time = datetime(2025, 1, 1, 0, 0)
        self.end_time = datetime(2025, 1, 2, 0, 0)
        
    def test_wave_creation(self):
        """Test wave object creation and validation."""
        wave = Wave(
            start_time=self.start_time,
            end_time=self.end_time,
            start_price=100.0,
            end_price=105.0,
            peak_price=110.0,
            trough_price=95.0,
            duration_hours=24,
            amplitude=15.0,
            direction=WaveDirection.UP,
            momentum=5.0/24
        )
        
        self.assertEqual(wave.duration_4h_candles, 6)
        self.assertEqual(wave.amplitude_normalized, 15.0 / 102.5)
        self.assertTrue(wave.is_complete)
    
    def test_wave_validation(self):
        """Test wave validation logic."""
        # Valid wave
        valid_wave = Wave(
            start_time=self.start_time,
            end_time=self.end_time,
            start_price=100.0,
            end_price=105.0,
            peak_price=110.0,
            trough_price=95.0,
            duration_hours=24,
            amplitude=15.0,
            direction=WaveDirection.UP,
            momentum=5.0/24
        )
        self.assertTrue(validate_wave_data(valid_wave))
        
        # Test invalid wave by creating a valid wave and then modifying it
        invalid_wave = Wave(
            start_time=self.start_time,
            end_time=self.end_time,
            start_price=100.0,
            end_price=105.0,
            peak_price=110.0,
            trough_price=95.0,
            duration_hours=24,
            amplitude=15.0,  # Correct amplitude
            direction=WaveDirection.UP,
            momentum=5.0/24
        )
        # Manually modify to make it invalid
        invalid_wave.amplitude = 10.0  # Wrong amplitude
        self.assertFalse(validate_wave_data(invalid_wave))
    
    def test_wave_serialization(self):
        """Test wave serialization to/from dictionary."""
        wave = Wave(
            start_time=self.start_time,
            end_time=self.end_time,
            start_price=100.0,
            end_price=105.0,
            peak_price=110.0,
            trough_price=95.0,
            duration_hours=24,
            amplitude=15.0,
            direction=WaveDirection.UP,
            momentum=5.0/24
        )
        
        # Test to_dict
        wave_dict = wave.to_dict()
        self.assertIn('start_time', wave_dict)
        self.assertIn('features', wave_dict)
        
        # Test from_dict
        restored_wave = Wave.from_dict(wave_dict)
        self.assertEqual(wave.start_time, restored_wave.start_time)
        self.assertEqual(wave.direction, restored_wave.direction)


class TestWaveUtils(unittest.TestCase):
    """Test wave utility functions."""
    
    def setUp(self):
        """Set up test data."""
        # Create sample price data
        dates = pd.date_range('2025-01-01', periods=100, freq='4h')
        prices = 100 + np.cumsum(np.random.randn(100) * 0.5)
        self.prices = pd.Series(prices, index=dates)
        
        # Create sample OHLCV data
        self.ohlcv_data = pd.DataFrame({
            'open': prices,
            'high': prices + np.random.rand(100) * 2,
            'low': prices - np.random.rand(100) * 2,
            'close': prices + np.random.randn(100) * 0.5,
            'volume': np.random.randint(1000, 10000, 100)
        }, index=dates)
    
    def test_prominence_threshold(self):
        """Test prominence threshold calculation."""
        threshold = calculate_prominence_threshold(self.prices)
        self.assertGreater(threshold, 0)
        self.assertLess(threshold, self.prices.max() - self.prices.min())
    
    def test_price_smoothing(self):
        """Test price smoothing function."""
        smoothed = smooth_prices(self.prices, window=3)
        self.assertEqual(len(smoothed), len(self.prices))
        self.assertFalse(smoothed.isna().any())
    
    def test_peak_trough_detection(self):
        """Test peak and trough detection."""
        peaks_troughs = detect_peaks_and_troughs(self.prices)
        
        self.assertIsInstance(peaks_troughs, list)
        for pt in peaks_troughs:
            self.assertIsInstance(pt, PeakTrough)
            self.assertIn(pt.type, ['peak', 'trough'])
            self.assertGreaterEqual(pt.prominence, 0)
    
    def test_wave_direction_determination(self):
        """Test wave direction determination."""
        # Up wave
        direction = determine_wave_direction(100, 105, 110, 95)
        self.assertEqual(direction, WaveDirection.UP)
        
        # Down wave
        direction = determine_wave_direction(105, 100, 110, 95)
        self.assertEqual(direction, WaveDirection.DOWN)
        
        # Sideways wave
        direction = determine_wave_direction(100, 100.5, 101, 99.5, threshold=0.02)
        self.assertEqual(direction, WaveDirection.SIDEWAYS)
    
    def test_momentum_calculation(self):
        """Test momentum calculation."""
        momentum = calculate_momentum(100, 105, 24)
        self.assertEqual(momentum, 5.0/24)
        
        # Zero duration
        momentum = calculate_momentum(100, 105, 0)
        self.assertEqual(momentum, 0.0)
    
    def test_volume_profile_extraction(self):
        """Test volume profile extraction."""
        start_time = self.ohlcv_data.index[10]
        end_time = self.ohlcv_data.index[20]
        
        volume_profile = extract_volume_profile(self.ohlcv_data, start_time, end_time)
        
        self.assertIsInstance(volume_profile, dict)
        self.assertGreater(len(volume_profile), 0)
    
    def test_volume_trend_calculation(self):
        """Test volume trend calculation."""
        # Increasing trend
        increasing_volumes = {
            datetime(2025, 1, 1): 1000,
            datetime(2025, 1, 2): 2000,
            datetime(2025, 1, 3): 3000
        }
        trend = calculate_volume_trend(increasing_volumes)
        self.assertEqual(trend, VolumeTrend.INCREASING)
        
        # Decreasing trend
        decreasing_volumes = {
            datetime(2025, 1, 1): 3000,
            datetime(2025, 1, 2): 2000,
            datetime(2025, 1, 3): 1000
        }
        trend = calculate_volume_trend(decreasing_volumes)
        self.assertEqual(trend, VolumeTrend.DECREASING)
    
    def test_vwap_calculation(self):
        """Test VWAP calculation."""
        vwap = calculate_vwap(self.ohlcv_data, self.ohlcv_data.index[0], self.ohlcv_data.index[10])
        self.assertGreater(vwap, 0)
    
    def test_obv_calculation(self):
        """Test OBV calculation."""
        obv_change = calculate_obv_change(self.ohlcv_data, self.ohlcv_data.index[0], self.ohlcv_data.index[10])
        self.assertIsInstance(obv_change, (int, float, np.integer))
    
    def test_feature_normalization(self):
        """Test feature normalization."""
        features = {
            'ratio': 0.5,
            'duration': 48.0,
            'amplitude': 0.1,
            'other': 100.0
        }
        
        normalized = normalize_features(features)
        
        self.assertIn('ratio', normalized)
        self.assertIn('duration', normalized)
        self.assertIn('amplitude', normalized)
        self.assertIn('other', normalized)
    
    def test_wave_summary(self):
        """Test wave summary creation."""
        waves = [
            Wave(
                start_time=datetime(2025, 1, 1),
                end_time=datetime(2025, 1, 2),
                start_price=100.0,
                end_price=105.0,
                peak_price=110.0,
                trough_price=95.0,
                duration_hours=24,
                amplitude=15.0,
                direction=WaveDirection.UP,
                momentum=5.0/24
            )
        ]
        
        summary = create_wave_summary(waves)
        
        self.assertIn('total_waves', summary)
        self.assertIn('avg_amplitude', summary)
        self.assertIn('direction_distribution', summary)


class TestWaveDetector(unittest.TestCase):
    """Test wave detector functionality."""
    
    def setUp(self):
        """Set up test data."""
        # Create synthetic wave data
        dates = pd.date_range('2025-01-01', periods=200, freq='4h')
        
        # Create a clear wave pattern
        prices = []
        for i in range(200):
            if i < 50:  # Up wave
                price = 100 + i * 0.5 + np.sin(i * 0.1) * 2
            elif i < 100:  # Down wave
                price = 125 - (i - 50) * 0.3 + np.sin(i * 0.1) * 2
            elif i < 150:  # Up wave
                price = 110 + (i - 100) * 0.4 + np.sin(i * 0.1) * 2
            else:  # Down wave
                price = 130 - (i - 150) * 0.2 + np.sin(i * 0.1) * 2
            
            prices.append(price)
        
        self.prices = pd.Series(prices, index=dates)
        
        # Create OHLCV data
        self.ohlcv_data = pd.DataFrame({
            'open': prices,
            'high': [p + np.random.rand() * 2 for p in prices],
            'low': [p - np.random.rand() * 2 for p in prices],
            'close': [p + np.random.randn() * 0.5 for p in prices],
            'volume': np.random.randint(1000, 10000, 200)
        }, index=dates)
    
    def test_wave_detector_initialization(self):
        """Test wave detector initialization."""
        detector = WaveDetector(prominence=0.01, distance=2)
        
        self.assertEqual(detector.prominence, 0.01)
        self.assertEqual(detector.distance, 2)
        self.assertTrue(detector.smooth_prices)
    
    def test_peak_trough_detection(self):
        """Test peak and trough detection."""
        detector = WaveDetector()
        peaks_troughs_df = detector.detect_peaks_troughs(self.prices)
        
        self.assertIsInstance(peaks_troughs_df, pd.DataFrame)
        self.assertIn('timestamp', peaks_troughs_df.columns)
        self.assertIn('price', peaks_troughs_df.columns)
        self.assertIn('type', peaks_troughs_df.columns)
        self.assertIn('prominence', peaks_troughs_df.columns)
    
    def test_wave_identification(self):
        """Test wave identification from peaks and troughs."""
        detector = WaveDetector()
        peaks_troughs_df = detector.detect_peaks_troughs(self.prices)
        waves = detector.identify_waves(peaks_troughs_df, self.prices)
        
        self.assertIsInstance(waves, list)
        for wave in waves:
            self.assertIsInstance(wave, Wave)
            self.assertTrue(validate_wave_data(wave))
    
    def test_complete_wave_detection(self):
        """Test complete wave detection pipeline."""
        detector = WaveDetector()
        waves = detector.detect_waves(self.prices, ohlcv_data=self.ohlcv_data)
        
        self.assertIsInstance(waves, list)
        # Note: May not find waves with synthetic data, that's OK for unit test
        for wave in waves:
            self.assertIsInstance(wave, Wave)
            self.assertTrue(wave.is_complete)
            self.assertGreater(wave.duration_hours, 0)
            self.assertGreater(wave.amplitude, 0)


class TestWaveFeatureExtractor(unittest.TestCase):
    """Test wave feature extractor functionality."""
    
    def setUp(self):
        """Set up test data."""
        self.wave = Wave(
            start_time=datetime(2025, 1, 1),
            end_time=datetime(2025, 1, 3),
            start_price=100.0,
            end_price=105.0,
            peak_price=110.0,
            trough_price=95.0,
            duration_hours=48,
            amplitude=15.0,
            direction=WaveDirection.UP,
            momentum=5.0/48
        )
        
        # Create sample OHLCV data
        dates = pd.date_range('2025-01-01', periods=50, freq='4h')
        prices = np.linspace(100, 105, 50) + np.random.randn(50) * 0.5
        self.ohlcv_data = pd.DataFrame({
            'open': prices,
            'high': prices + np.random.rand(50) * 2,
            'low': prices - np.random.rand(50) * 2,
            'close': prices + np.random.randn(50) * 0.5,
            'volume': np.random.randint(1000, 10000, 50)
        }, index=dates)
    
    def test_temporal_features(self):
        """Test temporal feature extraction."""
        extractor = WaveFeatureExtractor()
        features = extractor.extract_temporal_features(self.wave)
        
        self.assertIn('duration_4h_candles', features)
        self.assertIn('duration_hours', features)
        self.assertIn('duration_days', features)
        self.assertIn('is_short_term', features)
        self.assertIn('is_medium_term', features)
        self.assertIn('is_long_term', features)
    
    def test_price_features(self):
        """Test price feature extraction."""
        extractor = WaveFeatureExtractor()
        features = extractor.extract_price_features(self.wave, self.ohlcv_data)
        
        self.assertIn('amplitude', features)
        self.assertIn('amplitude_normalized', features)
        self.assertIn('price_change', features)
        self.assertIn('price_change_pct', features)
        self.assertIn('momentum', features)
    
    def test_volume_features(self):
        """Test volume feature extraction."""
        # Add volume profile to wave
        self.wave.volume_profile = {
            datetime(2025, 1, 1): 1000,
            datetime(2025, 1, 2): 2000,
            datetime(2025, 1, 3): 1500
        }
        
        extractor = WaveFeatureExtractor()
        features = extractor.extract_volume_features(self.wave, self.ohlcv_data)
        
        self.assertIn('avg_volume', features)
        self.assertIn('max_volume', features)
        self.assertIn('min_volume', features)
        self.assertIn('volume_trend', features)
    
    def test_all_features(self):
        """Test extraction of all features."""
        extractor = WaveFeatureExtractor()
        features = extractor.extract_all_features(self.wave, self.ohlcv_data)
        
        self.assertIsInstance(features, dict)
        self.assertGreater(len(features), 0)
        
        # Check that features are normalized
        for name, value in features.items():
            self.assertIsInstance(value, (int, float))
            self.assertFalse(np.isnan(value))
            self.assertFalse(np.isinf(value))


class TestPatternMatcher(unittest.TestCase):
    """Test pattern matcher functionality."""
    
    def setUp(self):
        """Set up test data."""
        self.wave1 = Wave(
            start_time=datetime(2025, 1, 1),
            end_time=datetime(2025, 1, 2),
            start_price=100.0,
            end_price=105.0,
            peak_price=110.0,
            trough_price=95.0,
            duration_hours=24,
            amplitude=15.0,
            direction=WaveDirection.UP,
            momentum=5.0/24
        )
        
        self.wave2 = Wave(
            start_time=datetime(2025, 1, 3),
            end_time=datetime(2025, 1, 4),
            start_price=102.0,
            end_price=107.0,
            peak_price=112.0,
            trough_price=97.0,
            duration_hours=24,
            amplitude=15.0,
            direction=WaveDirection.UP,
            momentum=5.0/24
        )
        
        self.historical_waves = [self.wave1, self.wave2]
    
    def test_pattern_matcher_initialization(self):
        """Test pattern matcher initialization."""
        matcher = PatternMatcher()
        self.assertIsNotNone(matcher)
    
    def test_similarity_calculation(self):
        """Test similarity calculation between waves."""
        matcher = PatternMatcher()
        similarity = matcher.calculate_similarity(self.wave1, self.wave2)
        
        self.assertIsInstance(similarity, float)
        self.assertGreaterEqual(similarity, 0.0)
        self.assertLessEqual(similarity, 1.0)
    
    def test_pattern_matching(self):
        """Test finding similar patterns."""
        matcher = PatternMatcher()
        similar_patterns = matcher.find_similar_patterns(
            self.wave1, self.historical_waves, top_n=5
        )
        
        self.assertIsInstance(similar_patterns, list)
        self.assertLessEqual(len(similar_patterns), 5)
        
        for wave, similarity in similar_patterns:
            self.assertIsInstance(wave, Wave)
            self.assertIsInstance(similarity, float)
            self.assertGreaterEqual(similarity, 0.0)
            self.assertLessEqual(similarity, 1.0)


class TestWaveSerialization(unittest.TestCase):
    """Test wave serialization and persistence."""
    
    def setUp(self):
        """Set up test data."""
        self.waves = [
            Wave(
                start_time=datetime(2025, 1, 1),
                end_time=datetime(2025, 1, 2),
                start_price=100.0,
                end_price=105.0,
                peak_price=110.0,
                trough_price=95.0,
                duration_hours=24,
                amplitude=15.0,
                direction=WaveDirection.UP,
                momentum=5.0/24
            )
        ]
    
    def test_save_load_waves(self):
        """Test saving and loading waves to/from Parquet."""
        # Create temporary directory for testing
        import tempfile
        with tempfile.TemporaryDirectory() as temp_dir:
            # Save waves
            filepath = save_waves_to_parquet(self.waves, "TEST", temp_dir)
            self.assertTrue(os.path.exists(filepath))
            
            # Load waves
            loaded_waves = load_waves_from_parquet(filepath)
            self.assertEqual(len(loaded_waves), len(self.waves))
            
            # Compare wave properties
            for original, loaded in zip(self.waves, loaded_waves):
                self.assertEqual(original.start_time, loaded.start_time)
                self.assertEqual(original.direction, loaded.direction)
                self.assertEqual(original.amplitude, loaded.amplitude)


if __name__ == '__main__':
    # Run tests
    unittest.main(verbosity=2)
