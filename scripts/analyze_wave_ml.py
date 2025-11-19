#!/usr/bin/env python3
import sys, pandas as pd, numpy as np
sys.path.insert(0, '/Users/ericpeterson/Attention-Based-Multi-Timeframe-Transformer')

from main_production_system.dashboard.core.data_pipeline import get_data_and_features
from main_production_system.dashboard.core.model_manager import generate_ml_signals

print("="*100)
print("🧬 WAVE ML ANALYSIS - Current Model Performance")
print("="*100)

symbols = ['CRWD', 'AAPL', 'SPY']
timeframes = ['1h']
results = []

for symbol in symbols:
    for timeframe in timeframes:
        print(f"\n📊 {symbol} {timeframe}...", end=" ")
        try:
            df_raw, df_features = get_data_and_features(symbol=symbol, timeframe=timeframe, force_refresh=False)
            signals = generate_ml_signals(df_features)
            
            if signals is not None and len(signals) > 0:
                signal_vals = signals['signal'].values
                bullish = (signal_vals > 0).sum()
                bearish = (signal_vals < 0).sum()
                neutral = (signal_vals == 0).sum()
                conf = signals.get('confidence', np.ones(len(signals))*0.5).values.mean()
                
                print(f"✅ Bull:{bullish} Bear:{bearish} Neutral:{neutral} AvgConf:{conf:.2f}")
                results.append({'Symbol':symbol, 'TF':timeframe, 'Bullish':bullish, 'Bearish':bearish, 'Conf':conf})
            else:
                print("⚠️  No signals")
        except Exception as e:
            print(f"❌ {e}")

print(f"\n{'='*100}\nSUMMARY\n{'='*100}\n")
if results:
    print(pd.DataFrame(results).to_string(index=False))
else:
    print("No results")
