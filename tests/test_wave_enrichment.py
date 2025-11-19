from __future__ import annotations

from core.wave_detection.enhanced_wave_detector import EnhancedWaveDetector
from tests.utils import load_data


def test_wave_feature_enrichment():
    # Use SPY 1h, 30 days
    df = load_data('SPY', '1h', days=30)

    detector = EnhancedWaveDetector()
    waves = detector.detect_waves_enhanced(df, timeframe='1h')

    # Validate
    assert len(waves) > 0, "Should detect at least one wave"
    assert 'features' in waves[0], "Wave should have features dict"
    assert 'eng_st_trend_dir' in waves[0]['features']

    # Inspect enrichment
    for i, wave in enumerate(waves[:3]):  # First 3 waves
        print(f"\nWave {i} features:")
        print(wave['features'])


