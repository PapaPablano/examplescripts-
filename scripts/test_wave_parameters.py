#!/usr/bin/env python3
import sys, pandas as pd
sys.path.insert(0, '/Users/ericpeterson/Attention-Based-Multi-Timeframe-Transformer')

from main_production_system.dashboard.core.data_pipeline import get_data_and_features

print("="*100)
print("🧪 WAVE ML FEATURES AVAILABLE")
print("="*100 + "\n")

symbol, timeframe = 'CRWD', '1h'
df_raw, df_features = get_data_and_features(symbol=symbol, timeframe=timeframe, force_refresh=False)

print(f"Total features: {len(df_features.columns)}\n")

groups = {
    'Momentum': ['RSI','MACD','Momentum'],
    'Volatility': ['ATR','BBANDS','Volatility'],
    'Trend': ['SMA','EMA','DEMA','Trend'],
    'Volume': ['Volume','OBV'],
}

for category, keywords in groups.items():
    matching = [col for col in df_features.columns for kw in keywords if kw.lower() in col.lower()]
    if matching:
        print(f"{category}:")
        for feat in matching[:8]:
            print(f"  - {feat}")
        if len(matching) > 8:
            print(f"  ... +{len(matching)-8} more")
        print()

print("="*100)
print("RECOMMENDATION: Combine RSI + Trend indicators for wave detection")
print("="*100)
