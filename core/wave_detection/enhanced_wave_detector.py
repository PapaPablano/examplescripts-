from __future__ import annotations

from typing import List

import pandas as pd

from ..wave_pattern_recognition import WaveDetector
from .ultimate_feature_engineer import UltimateFeatureEngineer


class EnhancedWaveDetector(WaveDetector):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.feature_engineer = UltimateFeatureEngineer()

    def detect_waves_enhanced(self, df: pd.DataFrame, timeframe: str) -> List:
        """Detect waves with 39-feature enrichment."""
        # Ensure detector timeframe is aligned
        self.timeframe = timeframe
        # Adapt minimum duration by timeframe (in hours)
        if timeframe == '10min':
            self.min_wave_duration = 1
        elif timeframe == '1h':
            self.min_wave_duration = 2
        elif timeframe == '4h':
            self.min_wave_duration = 8
        # Generate ultimate feature set
        features = self.feature_engineer.create_features(df)

        # Detect waves using base implementation
        prices = df["close"]
        waves = super().detect_waves(prices, ohlcv_data=df)

        # Enrich with features
        for wave in waves:
            self._enrich_wave_with_39_features(wave, features)

        # Return serializable dicts (tests expect dict-like with 'features')
        return [w.to_dict() for w in waves]

    def _enrich_wave_with_39_features(self, wave, features: pd.DataFrame) -> None:
        """Attach aggregated 39-feature snapshot for the wave duration onto wave.features."""
        mask = (features.index >= wave.start_time) & (features.index <= wave.end_time)
        window = features.loc[mask]
        if window.empty:
            return

        # Aggregate using last-observation-carried-forward where appropriate; otherwise use mean
        agg = {}
        for col in window.columns:
            series = window[col]
            # Prefer last known state for directional/signal-like features
            if col in {
                "st_trend_dir",
                "st_long_entry",
                "st_short_entry",
            }:
                agg[col] = float(series.ffill().iloc[-1])
            else:
                agg[col] = float(series.mean(skipna=True)) if pd.api.types.is_numeric_dtype(series) else None

        # Merge into existing features dict
        wave.features.update({f"eng_{k}": v for k, v in agg.items() if v is not None})


