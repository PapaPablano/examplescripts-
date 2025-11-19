#!/usr/bin/env python3
import sys
sys.path.insert(0, '.')
import pandas as pd
import numpy as np

print('='*100)
print('🧪 SUPERTREND K-MEANS INTEGRATION VERIFICATION')
print('='*100)

try:
    # Step 1: Load data
    print('\n[1/5] Loading data pipeline...')
    from main_production_system.dashboard.core.data_pipeline import get_data_and_features_with_friendly_errors

    df_raw, df_features = get_data_and_features_with_friendly_errors(symbol='CRWD', timeframe='1h', days=30, use_polygon=False)
    print(f'✅ Loaded {len(df_raw)} candles with {len(df_features.columns)} features')

    # Step 2: Check SuperTrend features exist
    print('\n[2/5] Checking SuperTrend features...')
    required_features = [
        'supertrend_trend', 'supertrend_line', 'perf_ama',
        'atr_adaptive', 'supertrend_signal', 'target_factor', 'performance_index'
    ]

    missing = [f for f in required_features if f not in df_features.columns]
    if missing:
        print(f'❌ Missing features: {missing}')
    else:
        print(f'✅ All SuperTrend features present')

    # Step 3: Verify legacy features removed
    print('\n[3/5] Checking legacy features removed...')
    legacy_check = [c for c in df_features.columns if any(x in c.lower() for x in ['sma', 'ema', 'dema']) or c.lower().startswith('atr(')]
    if legacy_check:
        print(f'⚠️  Legacy features still present: {legacy_check[:10]} ... (showing up to 10)')
    else:
        print(f'✅ Legacy SMA/EMA/ATR features removed')

    # Step 4: Data quality checks
    print('\n[4/5] Data quality checks...')

    # Check SuperTrend values
    st_line = df_features['supertrend_line'].values if 'supertrend_line' in df_features.columns else np.array([])
    atr_adapt = df_features['atr_adaptive'].values if 'atr_adaptive' in df_features.columns else np.array([])

    if st_line.size > 0:
        print(f'  SuperTrend line:')
        print(f'    Min: ${np.nanmin(st_line):.2f}, Max: ${np.nanmax(st_line):.2f}')
        print(f'    NaN count: {np.isnan(st_line).sum()}')
    else:
        print('  SuperTrend line not present')

    if atr_adapt.size > 0:
        print(f'  ATR Adaptive:')
        print(f'    Min: ${np.nanmin(atr_adapt):.2f}, Max: ${np.nanmax(atr_adapt):.2f}')
        print(f'    NaN count: {np.isnan(atr_adapt).sum()}')
    else:
        print('  ATR Adaptive not present')

    # Trend signal check
    if 'supertrend_trend' in df_features.columns:
        trend = df_features['supertrend_trend'].values
        up_count = (trend == 1).sum()
        down_count = (trend == -1).sum()
        print(f'  Trend distribution:')
        print(f'    Uptrend: {up_count} ({up_count/len(trend)*100:.1f}%)')
        print(f'    Downtrend: {down_count} ({down_count/len(trend)*100:.1f}%)')

    # Performance index check
    if 'performance_index' in df_features.columns:
        perf_idx = df_features['performance_index'].values
        print(f'  Performance index (0-1 scale):')
        print(f'    Average: {np.nanmean(perf_idx):.4f}')
        print(f'    Range: {np.nanmin(perf_idx):.4f} to {np.nanmax(perf_idx):.4f}')
        if np.nanmean(perf_idx) > 0.3:
            print(f'    ✅ Good quality predictions from K-means')
        else:
            print(f'    ⚠️  Low quality (may need tuning)')

    # Step 5: Feature count summary
    print('\n[5/5] Feature architecture summary...')

    # Count by category
    momentum = [c for c in df_features.columns if any(x in c.lower() for x in ['rsi', 'macd'])]
    trend_cols = [c for c in df_features.columns if any(x in c.lower() for x in ['supertrend', 'perf_ama'])]
    volume = [c for c in df_features.columns if any(x in c.lower() for x in ['volume', 'obv'])]
    lags = [c for c in df_features.columns if '_lag_' in c.lower()]

    print(f'  Feature breakdown:')
    print(f'    Momentum (RSI/MACD): {len(momentum)} features')
    print(f'    Trend (SuperTrend): {len(trend_cols)} features')
    print(f'    Volume: {len(volume)} features')
    print(f'    Lags (t-1 to t-5): {len(lags)} features')
    print(f'    Other: {len(df_features.columns) - len(momentum) - len(trend_cols) - len(volume) - len(lags)}')
    print(f'    TOTAL: {len(df_features.columns)} features (expected ~45-50)')

    print('\n' + '='*100)
    print('✅ SUPERTREND INTEGRATION VERIFICATION COMPLETE')
    print('='*100)
    print(f'\n📊 Ready for dashboard visualization: SuperTrend line + ATR bands')

except Exception as e:
    print(f'\n❌ VERIFICATION FAILED: {e}')
    import traceback
    traceback.print_exc()
