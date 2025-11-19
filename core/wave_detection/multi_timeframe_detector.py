from __future__ import annotations

import time
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Dict, List, Optional

import pandas as pd

from core.wave_pattern_recognition import WaveDetector
from src.option_analysis.data_providers import DataProviderManager


class MultiTimeframeDetector:
    """Detect waves across multiple timeframes using DataProviderManager."""

    def __init__(self, timeframes: Optional[List[str]] = None) -> None:
        self.timeframes = timeframes or ['10min', '1h', '4h']
        self.detectors: Dict[str, WaveDetector] = {
            tf: WaveDetector(
                timeframe=tf,  # Pass timeframe for adaptive prominence
                prominence=None,  # let detector choose default by timeframe
                distance=4,
                min_wave_duration=8 if tf != '10min' else 6,
                max_wave_duration=240,
                smooth_prices=True
            )
            for tf in self.timeframes
        }
        self.provider_manager = DataProviderManager()
        self.last_fetch_time: Dict[str, float] = {}
        self.min_fetch_interval = 12  # seconds (5 per minute)

    def _default_lookbacks(self) -> Dict[str, int]:
        return {
            '10min': 7,   # days
            '1h': 30,
            '4h': 60,
        }

    def _rate_limited_fetch(self, symbol: str, timeframe: str, days: int) -> Optional[pd.DataFrame]:
        """Fetch with rate limiting"""
        key = f"{symbol}_{timeframe}"
        
        # Check if we need to wait
        if key in self.last_fetch_time:
            elapsed = time.time() - self.last_fetch_time[key]
            if elapsed < self.min_fetch_interval:
                wait_time = self.min_fetch_interval - elapsed
                print(f"Rate limiting: waiting {wait_time:.1f}s before {key}")
                time.sleep(wait_time)
        
        # Fetch data
        try:
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)
            df = self.provider_manager.fetch(symbol=symbol, start=start_date, end=end_date, interval=timeframe)
            self.last_fetch_time[key] = time.time()
            
            if df is None or df.empty:
                return None
            if 'timestamp' in df.columns:
                df = df.set_index('timestamp')
            if not isinstance(df.index, pd.DatetimeIndex):
                df.index = pd.to_datetime(df.index)
            return df
        except Exception as e:
            print(f"Fetch failed for {key}: {e}")
            return None

    @lru_cache(maxsize=128)
    def _get_cached_waves(self, symbol: str, timeframe: str, cache_key: str) -> List:
        """Cache waves for 10 minutes"""
        detector = self.detectors[timeframe]
        # This is a simplified cache - in production, you'd want more sophisticated caching
        return []

    def detect_all_timeframes(self, symbol: str, lookbacks: Optional[Dict[str, int]] = None, min_quality: float = 0.0) -> Dict[str, List]:
        """Detect waves on configured timeframes with rate limiting.

        Args:
            symbol: Ticker symbol
            lookbacks: Optional override for days per timeframe

        Returns:
            Dict timeframe -> List[Wave]
        """
        lb = lookbacks or self._default_lookbacks()
        results: Dict[str, List] = {}
        
        # Fetch in order: most important first (4h, 1h, 10min)
        priority_order = ['4h', '1h', '10min']
        for tf in priority_order:
            if tf not in self.detectors:
                continue
                
            print(f"Fetching {tf} data for {symbol}...")
            days = lb.get(tf, 30)
            df = self._rate_limited_fetch(symbol, tf, days)
            
            if df is None or df.empty:
                print(f"  → No data for {tf}")
                results[tf] = []
                continue
                
            detector = self.detectors[tf]
            waves = detector.detect_waves(df['close'], ohlcv_data=df, min_quality=min_quality)
            results[tf] = waves
            print(f"  → {len(waves)} waves detected")
        
        return results


