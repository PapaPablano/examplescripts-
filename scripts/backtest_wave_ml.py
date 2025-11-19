#!/usr/bin/env python3
import sys, pandas as pd, numpy as np
sys.path.insert(0, '/Users/ericpeterson/Attention-Based-Multi-Timeframe-Transformer')

from main_production_system.dashboard.core.data_pipeline import get_data_and_features
from main_production_system.dashboard.core.model_manager import generate_ml_signals

print("="*100)
print("📈 WAVE ML BACKTEST - Prediction Accuracy")
print("="*100 + "\n")

symbol, timeframe = 'CRWD', '1h'
print(f"Testing {symbol} {timeframe}...\n")

try:
    df_raw, df_features = get_data_and_features(symbol=symbol, timeframe=timeframe, force_refresh=False)
    signals = generate_ml_signals(df_features)
    
    if signals is None or len(signals) < 2:
        print("❌ Insufficient signal data")
        sys.exit(1)
    
    df_raw = df_raw.reset_index(drop=True)
    signals = signals.reset_index(drop=True)
    min_len = min(len(df_raw), len(signals))
    
    df_raw = df_raw.iloc[:min_len].copy()
    signals = signals.iloc[:min_len].copy()
    
    df_raw['signal'] = signals['signal'].values
    df_raw['confidence'] = signals.get('confidence', np.ones(len(signals))*0.5).values
    df_raw['next_close'] = df_raw['close'].shift(-1)
    df_raw['price_change'] = df_raw['next_close'] - df_raw['close']
    
    df_raw['signal_correct'] = ((df_raw['signal'] > 0) & (df_raw['price_change'] > 0)) | ((df_raw['signal'] < 0) & (df_raw['price_change'] < 0))
    
    total = len(df_raw)
    correct = df_raw['signal_correct'].sum()
    accuracy = (correct / total * 100) if total > 0 else 0
    
    print(f"Total signals: {total}")
    print(f"Correct: {correct}/{total}")
    print(f"Accuracy: {accuracy:.1f}%")
    print(f"Random baseline: 50%")
    print(f"Edge: {accuracy - 50:+.1f}%")
    
    print(f"\n{'─'*100}")
    for sig_type, name in [(-1, 'BEARISH'), (0, 'NEUTRAL'), (1, 'BULLISH')]:
        mask = df_raw['signal'] == sig_type
        if mask.sum() > 0:
            acc = (df_raw[mask]['signal_correct'].sum() / mask.sum() * 100)
            print(f"{name:<10}: {mask.sum():3d} signals, {acc:5.1f}% correct")

except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
