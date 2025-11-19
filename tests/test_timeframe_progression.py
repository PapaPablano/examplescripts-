from __future__ import annotations

from core.wave_detection.enhanced_wave_detector import EnhancedWaveDetector
from tests.utils import load_data


def test_spy_all_timeframes():
    timeframes = ['10min', '1h', '4h']
    detector = EnhancedWaveDetector()

    for tf in timeframes:
        df = load_data('SPY', tf, days=30)
        waves = detector.detect_waves_enhanced(df, timeframe=tf)

        print(f"\n{tf} Results:")
        print(f"  Bars: {len(df)}")
        print(f"  Waves: {len(waves)}")
        print(f"  Sample SuperTrend: {waves[0]['features'].get('eng_st_trend_dir') if waves else 'N/A'}")

        assert len(waves) > 0, f"Should detect waves in {tf}"


