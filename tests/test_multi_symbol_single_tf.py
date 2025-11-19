from __future__ import annotations

from core.wave_detection.enhanced_wave_detector import EnhancedWaveDetector
from tests.utils import load_data


def test_multiple_symbols_1h():
    symbols = ['SPY', 'QQQ', 'AAPL']
    detector = EnhancedWaveDetector()

    results = {}
    for symbol in symbols:
        df = load_data(symbol, '1h', days=30)
        waves = detector.detect_waves_enhanced(df, timeframe='1h')
        results[symbol] = {
            'wave_count': len(waves),
            'avg_features': len(waves[0]['features']) if waves else 0,
            'sample_st_trend': waves[0]['features'].get('eng_st_trend_dir') if waves else None,
        }

    # Compare
    for symbol, stats in results.items():
        print(f"{symbol}: {stats}")


