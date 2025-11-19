"""Test timeframe-conditional SuperTrend AI integration."""

from __future__ import annotations

import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from option_analysis.data_leakage_prevention import DataLeakagePrevention


def test_timeframe_conditional():
    """Test that SuperTrend AI is conditionally enabled based on timeframe."""
    
    # Load sample data
    csv_path = Path("CRWD_daily.csv")
    if not csv_path.exists():
        print("❌ CRWD_daily.csv not found")
        return
    
    df = pd.read_csv(csv_path)
    df = df.rename(columns={
        'Open': 'open', 'High': 'high', 'Low': 'low',
        'Close': 'close', 'Volume': 'volume'
    })
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df['target'] = df['close'].shift(-1).ffill()
    
    print(f"Loaded {len(df)} rows of data")
    
    dlp = DataLeakagePrevention(timestamp_col='timestamp', target_col='target')
    
    # Test cases
    # Feature counts for CRWD_daily.csv (close-only features, no volume_ma):
    # Baseline: 23 features (4 lags + 3 returns + 6 MA/std + 1 RSI + 5 KDJ + 2 MACD + 2 Bollinger)
    # With SuperTrend: 28 features (23 baseline + 5 SuperTrend AI)
    test_cases = [
        # (timeframe, enable_supertrend, expected_feature_count, description)
        ('4h', None, 28, 'Auto-detect 4h (intraday) → SuperTrend ON'),
        ('240', None, 28, 'Auto-detect 240 (4h) → SuperTrend ON'),
        ('240m', None, 28, 'Auto-detect 240m (4h) → SuperTrend ON'),
        ('1h', None, 28, 'Auto-detect 1h (intraday) → SuperTrend ON'),
        ('60', None, 28, 'Auto-detect 60 (1h) → SuperTrend ON'),
        ('15m', None, 28, 'Auto-detect 15m (intraday) → SuperTrend ON'),
        ('30m', None, 28, 'Auto-detect 30m (intraday) → SuperTrend ON'),
        ('daily', None, 23, 'Auto-detect daily → SuperTrend OFF'),
        ('1d', None, 23, 'Auto-detect 1d → SuperTrend OFF'),
        ('weekly', None, 23, 'Auto-detect weekly → SuperTrend OFF'),
        (None, True, 28, 'Manual override: enable_supertrend=True'),
        (None, False, 23, 'Manual override: enable_supertrend=False'),
        ('daily', True, 28, 'Manual override daily with enable=True'),
        ('4h', False, 23, 'Manual override 4h with enable=False'),
    ]
    
    print(f"\n{'=' * 90}")
    print("TIMEFRAME-CONDITIONAL SUPERTREND AI TEST")
    print(f"{'=' * 90}")
    
    passed = 0
    failed = 0
    
    for timeframe, enable, expected_count, description in test_cases:
        # Generate features
        features = dlp.create_forward_only_features(
            df,
            price_col='close',
            volume_col='volume',
            lags=(1, 2, 5, 10),
            returns_windows=(1, 5, 10),
            rolling_windows=(5, 10, 20),
            enable_supertrend=enable,
            timeframe=timeframe,
        )
        
        # Count engineered features
        engineered_cols = [col for col in features.columns if col.startswith('close_')]
        actual_count = len(engineered_cols)
        
        # Check for SuperTrend features
        supertrend_base_names = ['supertrend', 'trend_flag', 'perf_ama', 'supertrend_factor', 'perf_index']
        supertrend_cols = [f'close_{name}' for name in supertrend_base_names if f'close_{name}' in engineered_cols]
        has_supertrend = len(supertrend_cols) == 5
        
        # Validate
        if actual_count == expected_count:
            status = "✅ PASS"
            passed += 1
        else:
            status = "❌ FAIL"
            failed += 1
        
        st_status = "ON" if has_supertrend else "OFF"
        print(f"{status} {description}")
        print(f"     Timeframe: {timeframe or 'None'}, Enable: {enable}, Features: {actual_count}/{expected_count}, SuperTrend: {st_status}")
    
    print(f"\n{'=' * 90}")
    print(f"TEST RESULTS: {passed} passed, {failed} failed")
    print(f"{'=' * 90}")
    
    if failed == 0:
        print("✅ All tests passed! Timeframe-conditional integration working correctly.")
    else:
        print(f"⚠️  {failed} test(s) failed. Check implementation.")
    
    # Demonstrate usage examples
    print(f"\n{'=' * 90}")
    print("USAGE EXAMPLES")
    print(f"{'=' * 90}")
    
    print("\n# Auto-detect from timeframe (recommended):")
    print("features = dlp.create_forward_only_features(df, timeframe='4h')  # SuperTrend ON")
    print("features = dlp.create_forward_only_features(df, timeframe='daily')  # SuperTrend OFF")
    
    print("\n# Manual override:")
    print("features = dlp.create_forward_only_features(df, enable_supertrend=True)  # Force ON")
    print("features = dlp.create_forward_only_features(df, enable_supertrend=False)  # Force OFF")
    
    print("\n# Override auto-detection:")
    print("features = dlp.create_forward_only_features(df, timeframe='daily', enable_supertrend=True)")
    print("# timeframe='daily' suggests OFF, but enable_supertrend=True overrides it")


if __name__ == '__main__':
    test_timeframe_conditional()
