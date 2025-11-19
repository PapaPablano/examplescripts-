#!/usr/bin/env python3
"""
Backtest SuperTrend K-Means vs Baseline SMA/EMA/ATR

- Loads OHLCV and current SuperTrend-enabled features via data pipeline
- Builds a synthetic baseline feature set (SMA20/50/200, EMA12/26, ATR14)
- Runs model inference if available; otherwise computes heuristic metrics
- Reports accuracy-like and profitability stats; exports CSV summary
"""

import sys
sys.path.insert(0, '.')
from pathlib import Path
from datetime import datetime
import pandas as pd
import numpy as np

SYMBOLS = ['CRWD', 'AAPL', 'SPY']
TIMEFRAMES = ['1h', '4h', '1d']

from main_production_system.dashboard.core.data_pipeline import get_data_and_features_with_friendly_errors


def build_baseline_features(df_raw: pd.DataFrame) -> pd.DataFrame:
    df = df_raw.copy()
    # Ensure lowercase
    df.columns = [c.lower() for c in df.columns]
    if 'close' not in df.columns:
        raise ValueError("close column missing in raw data")
    # SMA/EMA
    df['sma_20'] = df['close'].rolling(20, min_periods=20).mean()
    df['sma_50'] = df['close'].rolling(50, min_periods=50).mean()
    df['sma_200'] = df['close'].rolling(200, min_periods=200).mean()
    df['ema_12'] = df['close'].ewm(span=12, adjust=False).mean()
    df['ema_26'] = df['close'].ewm(span=26, adjust=False).mean()
    # ATR14
    if all(k in df.columns for k in ['high', 'low', 'close']):
        high_low = (df['high'] - df['low']).abs()
        high_close = (df['high'] - df['close'].shift()).abs()
        low_close = (df['low'] - df['close'].shift()).abs()
        tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        df['atr_14'] = tr.rolling(14, min_periods=14).mean()
    # Keep only features
    features = df[[c for c in df.columns if c not in ['open', 'high', 'low', 'close', 'volume', 'date', 'time']]]
    return features.dropna().reset_index(drop=True)


def directional_metrics(df_prices: pd.DataFrame) -> dict:
    prices = df_prices.copy().reset_index(drop=True)
    prices['next_close'] = prices['close'].shift(-1)
    prices['ret'] = (prices['next_close'] - prices['close']) / prices['close']
    up = (prices['ret'] > 0).sum()
    down = (prices['ret'] < 0).sum()
    total = up + down if (up + down) > 0 else 1
    win_rate = up / total
    sharpe_like = (prices['ret'].mean() / (prices['ret'].std() + 1e-9)) * np.sqrt(252) if prices['ret'].std() > 0 else 0
    cum = (1 + prices['ret'].fillna(0)).cumprod()
    max_dd = ((cum - cum.cummax()) / (cum.cummax() + 1e-9)).min()
    return {
        'win_rate': win_rate,
        'avg_ret': float(prices['ret'].mean()),
        'vol': float(prices['ret'].std()),
        'sharpe_like': float(sharpe_like),
        'max_drawdown': float(max_dd),
    }


def try_model_inference(df_features: pd.DataFrame, df_raw: pd.DataFrame) -> dict:
    try:
        from main_production_system.dashboard.core.model_manager import predict_signal
        models = {}
        res = predict_signal(df_features=df_features, models_dict=models, df_ohlcv=df_raw)
        return {
            'signal': res.get('signal'),
            'confidence': res.get('confidence'),
        }
    except Exception:
        return {}


def run_backtest() -> pd.DataFrame:
    rows = []
    for symbol in SYMBOLS:
        for tf in TIMEFRAMES:
            try:
                df_raw, df_features_st = get_data_and_features_with_friendly_errors(symbol=symbol, timeframe=tf, days=60, use_polygon=False)
                # Normalize column case for prices
                df_prices = df_raw.copy()
                df_prices.columns = [c.lower() for c in df_prices.columns]
                # Build baseline features locally
                baseline_feats = build_baseline_features(df_prices)
                # Simple metrics (directional)
                dm = directional_metrics(df_prices)
                # Attempt model inference (if available)
                model_info_st = try_model_inference(df_features_st, df_raw)
                model_info_base = try_model_inference(baseline_feats, df_raw)
                rows.append({
                    'symbol': symbol,
                    'timeframe': tf,
                    'rows': len(df_raw),
                    'features_st': len(df_features_st.columns),
                    'features_baseline': len(baseline_feats.columns),
                    **{f'dir_{k}': v for k, v in dm.items()},
                    'model_signal_st': model_info_st.get('signal'),
                    'model_conf_st': model_info_st.get('confidence'),
                    'model_signal_baseline': model_info_base.get('signal'),
                    'model_conf_baseline': model_info_base.get('confidence'),
                })
            except Exception as e:
                rows.append({
                    'symbol': symbol,
                    'timeframe': tf,
                    'error': str(e)[:120],
                })
    return pd.DataFrame(rows)


if __name__ == '__main__':
    print('=' * 100)
    print('Backtest: SuperTrend vs Baseline')
    print('=' * 100)
    df_results = run_backtest()
    out_dir = Path('outputs/backtests')
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    out_path = out_dir / f'supertrend_vs_baseline_{ts}.csv'
    df_results.to_csv(out_path, index=False)
    print('Saved results to:', out_path)
    with pd.option_context('display.max_columns', None):
        print(df_results)


