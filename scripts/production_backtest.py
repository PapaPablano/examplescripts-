#!/usr/bin/env python3
"""
PHASE 3: Algorithm Backtesting - SuperTrend vs Baseline Comparison

Tests SuperTrend K-Means integration against baseline SMA/EMA/ATR methods.
Compares signal quality, win rate, Sharpe ratio, and confidence intervals.
"""

import sys
sys.path.insert(0, '.')

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import warnings
import os
from pathlib import Path
warnings.filterwarnings('ignore')

from main_production_system.dashboard.core.data_pipeline import get_data_and_features
# from main_production_system.dashboard.core.model_manager import load_ml_models, predict_signal

print('='*120)
print('🧪 PRODUCTION BACKTEST: SuperTrend vs Baseline')
print('='*120)
print()

# ============================================================================
# CONFIGURATION
# ============================================================================
SYMBOL = 'CRWD'
TIMEFRAME = '1h'
DAYS = 180

# Output directory
OUTPUT_DIR = Path('outputs/backtests')
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================================
# PART 1: DATA LOADING
# ============================================================================
print(f'[1/6] Loading data for {SYMBOL} ({TIMEFRAME})...')
print('─'*120)

try:
    df_raw, df_features = get_data_and_features(SYMBOL, TIMEFRAME, DAYS)
    print(f'✅ Data loaded: {len(df_raw)} rows, {len(df_features.columns)} features')
except Exception as e:
    print(f'❌ Data loading failed: {e}')
    sys.exit(1)

print()

# ============================================================================
# PART 2: BASELINE STRATEGY (SMA/EMA/ATR)
# ============================================================================
print(f'[2/6] Calculating baseline strategy (SMA/EMA/ATR)...')
print('─'*120)

df_baseline = df_raw.copy()

# Calculate baseline indicators
df_baseline['sma_20'] = df_baseline['close'].rolling(window=20).mean()
df_baseline['sma_50'] = df_baseline['close'].rolling(window=50).mean()
df_baseline['ema_12'] = df_baseline['close'].ewm(span=12, adjust=False).mean()
df_baseline['ema_26'] = df_baseline['close'].ewm(span=26, adjust=False).mean()
df_baseline['atr_14'] = (
    pd.concat([
        df_baseline['high'] - df_baseline['low'],
        (df_baseline['high'] - df_baseline['close'].shift()).abs(),
        (df_baseline['low'] - df_baseline['close'].shift()).abs()
    ], axis=1).max(axis=1).rolling(window=14).mean()
)

# Baseline signals: Buy when SMA20 > SMA50 and EMA12 > EMA26
df_baseline['baseline_signal'] = 0
df_baseline.loc[
    (df_baseline['sma_20'] > df_baseline['sma_50']) & 
    (df_baseline['ema_12'] > df_baseline['ema_26']),
    'baseline_signal'
] = 1
df_baseline.loc[
    (df_baseline['sma_20'] < df_baseline['sma_50']) & 
    (df_baseline['ema_12'] < df_baseline['ema_26']),
    'baseline_signal'
] = -1

# Calculate forward returns
df_baseline['next_close'] = df_baseline['close'].shift(-1)
df_baseline['return'] = (df_baseline['next_close'] - df_baseline['close']) / df_baseline['close']
df_baseline['strategy_return'] = df_baseline['baseline_signal'].shift(1) * df_baseline['return']

# Drop NaN rows
df_baseline = df_baseline.dropna()

print(f'✅ Baseline signals: {len(df_baseline[df_baseline["baseline_signal"] != 0])} signals generated')
print()

# ============================================================================
# PART 3: SUPERTREND STRATEGY
# ============================================================================
print(f'[3/6] Calculating SuperTrend strategy...')
print('─'*120)

df_supertrend = df_raw.copy()

# Use SuperTrend from features
if 'SuperTrend' in df_features.columns:
    df_supertrend['SuperTrend'] = df_features['SuperTrend'].values
    df_supertrend['st_trend_dir'] = df_features.get('st_trend_dir', df_features['SuperTrend']).values
elif 'st_trend_dir' in df_features.columns:
    df_supertrend['SuperTrend'] = df_features['st_trend_dir'].values
    df_supertrend['st_trend_dir'] = df_features['st_trend_dir'].values
else:
    print('⚠️ SuperTrend column not found, using fallback')
    # Fallback: use close_ma_20 as proxy
    df_supertrend['SuperTrend'] = df_features.get('close_ma_20', df_raw['close'].rolling(20).mean()).values
    df_supertrend['st_trend_dir'] = np.where(
        df_supertrend['close'] > df_supertrend['SuperTrend'], 1, -1
    )

# SuperTrend signals: Buy when trend is positive (1), Sell when negative (-1)
df_supertrend['supertrend_signal'] = df_supertrend['st_trend_dir'].fillna(0).astype(int)

# Calculate forward returns
df_supertrend['next_close'] = df_supertrend['close'].shift(-1)
df_supertrend['return'] = (df_supertrend['next_close'] - df_supertrend['close']) / df_supertrend['close']
df_supertrend['strategy_return'] = df_supertrend['supertrend_signal'].shift(1) * df_supertrend['return']

# Drop NaN rows
df_supertrend = df_supertrend.dropna()

print(f'✅ SuperTrend signals: {len(df_supertrend[df_supertrend["supertrend_signal"] != 0])} signals generated')
print()

# ============================================================================
# PART 4: METRICS CALCULATION
# ============================================================================
print(f'[4/6] Calculating performance metrics...')
print('─'*120)

def calculate_metrics(df, strategy_name):
    """Calculate comprehensive performance metrics."""
    if len(df) == 0:
        return {}
    
    # Returns
    returns = df['strategy_return'].dropna()
    if len(returns) == 0:
        return {}
    
    # Cumulative returns
    cumulative = (1 + returns).cumprod()
    total_return = cumulative.iloc[-1] - 1
    
    # Annualized metrics
    periods_per_year = {'1h': 252*24, '4h': 252*6, '1d': 252}.get(TIMEFRAME, 252)
    n_periods = len(returns)
    annual_return = total_return * (periods_per_year / n_periods)
    
    # Volatility
    volatility = returns.std() * np.sqrt(periods_per_year)
    
    # Sharpe ratio
    sharpe = (annual_return / volatility) if volatility > 0 else 0
    
    # Sortino ratio (downside deviation only)
    downside_returns = returns[returns < 0]
    downside_std = downside_returns.std() * np.sqrt(periods_per_year) if len(downside_returns) > 0 else 0
    sortino = (annual_return / downside_std) if downside_std > 0 else 0
    
    # Max drawdown
    cummax = cumulative.cummax()
    drawdown = (cumulative - cummax) / cummax
    max_drawdown = drawdown.min()
    
    # Win rate
    winning_trades = (returns > 0).sum()
    total_trades = len(returns[returns != 0])
    win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
    
    # Signal count
    signal_count = len(df[df['strategy_return'] != 0])
    
    return {
        'strategy': strategy_name,
        'total_return': total_return * 100,
        'annual_return': annual_return * 100,
        'volatility': volatility * 100,
        'sharpe_ratio': sharpe,
        'sortino_ratio': sortino,
        'max_drawdown': max_drawdown * 100,
        'win_rate': win_rate,
        'signal_count': signal_count,
        'total_trades': total_trades
    }

# Calculate metrics for both strategies
baseline_metrics = calculate_metrics(df_baseline, 'Baseline (SMA/EMA/ATR)')
supertrend_metrics = calculate_metrics(df_supertrend, 'SuperTrend (NEW)')

print('✅ Metrics calculated')
print()

# ============================================================================
# PART 5: CONFIDENCE INTERVAL CALIBRATION
# ============================================================================
print(f'[5/6] Testing confidence interval calibration...')
print('─'*120)

# Calculate price movements
df_ci = df_raw.copy()
df_ci['next_close'] = df_ci['close'].shift(-1)
df_ci['price_change'] = (df_ci['next_close'] - df_ci['close']) / df_ci['close']
df_ci = df_ci.dropna()

# Calculate volatility
volatility = df_ci['price_change'].std()

# Generate confidence intervals
df_ci['ci_90_lower'] = df_ci['close'] * (1 - 1.645 * volatility)
df_ci['ci_90_upper'] = df_ci['close'] * (1 + 1.645 * volatility)
df_ci['ci_95_lower'] = df_ci['close'] * (1 - 1.96 * volatility)
df_ci['ci_95_upper'] = df_ci['close'] * (1 + 1.96 * volatility)
df_ci['ci_99_lower'] = df_ci['close'] * (1 - 2.576 * volatility)
df_ci['ci_99_upper'] = df_ci['close'] * (1 + 2.576 * volatility)

# Check if actual price is within confidence intervals
df_ci['in_90_ci'] = (df_ci['next_close'] >= df_ci['ci_90_lower']) & (df_ci['next_close'] <= df_ci['ci_90_upper'])
df_ci['in_95_ci'] = (df_ci['next_close'] >= df_ci['ci_95_lower']) & (df_ci['next_close'] <= df_ci['ci_95_upper'])
df_ci['in_99_ci'] = (df_ci['next_close'] >= df_ci['ci_99_lower']) & (df_ci['next_close'] <= df_ci['ci_99_upper'])

ci_90_coverage = df_ci['in_90_ci'].mean() * 100
ci_95_coverage = df_ci['in_95_ci'].mean() * 100
ci_99_coverage = df_ci['in_99_ci'].mean() * 100

print(f'✅ Confidence Interval Coverage:')
print(f'   90% CI: {ci_90_coverage:.1f}% (target: ~90%)')
print(f'   95% CI: {ci_95_coverage:.1f}% (target: ~95%)')
print(f'   99% CI: {ci_99_coverage:.1f}% (target: ~99%)')
print()

# ============================================================================
# PART 6: RESULTS SUMMARY & EXPORT
# ============================================================================
print(f'[6/6] Generating results summary...')
print('─'*120)

# Combine metrics
results = pd.DataFrame([baseline_metrics, supertrend_metrics])

# Calculate improvements
if len(results) == 2:
    results['win_rate_improvement'] = results['win_rate'].diff()
    results['sharpe_improvement'] = results['sharpe_ratio'].diff()
    results['drawdown_improvement'] = results['max_drawdown'].diff()
    
    # Mark improvements
    supertrend_row = results[results['strategy'] == 'SuperTrend (NEW)']
    if len(supertrend_row) > 0:
        wr_improve = supertrend_row['win_rate_improvement'].iloc[0]
        sharpe_improve = supertrend_row['sharpe_improvement'].iloc[0]
        dd_improve = supertrend_row['drawdown_improvement'].iloc[0]
        
        results.loc[results['strategy'] == 'SuperTrend (NEW)', 'win_rate_improvement'] = wr_improve
        results.loc[results['strategy'] == 'SuperTrend (NEW)', 'sharpe_improvement'] = sharpe_improve
        results.loc[results['strategy'] == 'SuperTrend (NEW)', 'drawdown_improvement'] = dd_improve

print('='*120)
print('📊 BACKTEST RESULTS')
print('='*120)
print()

for _, row in results.iterrows():
    strategy = row['strategy']
    print(f'{strategy}:')
    print(f'  Win rate: {row["win_rate"]:.1f}%', end='')
    if 'win_rate_improvement' in row and not pd.isna(row['win_rate_improvement']):
        change = row['win_rate_improvement']
        arrow = '↑' if change > 0 else '↓' if change < 0 else ''
        print(f' ({change:+.1f}% {arrow})' if change != 0 else '')
    else:
        print()
    
    print(f'  Sharpe ratio: {row["sharpe_ratio"]:.2f}', end='')
    if 'sharpe_improvement' in row and not pd.isna(row['sharpe_improvement']):
        change = row['sharpe_improvement']
        arrow = '↑' if change > 0 else '↓' if change < 0 else ''
        print(f' ({change:+.2f} {arrow})' if change != 0 else '')
    else:
        print()
    
    print(f'  Max drawdown: {row["max_drawdown"]:.2f}%', end='')
    if 'drawdown_improvement' in row and not pd.isna(row['drawdown_improvement']):
        change = row['drawdown_improvement']
        arrow = '↑' if change > 0 else '↓' if change < 0 else ''
        print(f' ({change:+.2f}% {arrow})' if change != 0 else '')
    else:
        print()
    
    print(f'  Sortino ratio: {row["sortino_ratio"]:.2f}')
    print(f'  Annual return: {row["annual_return"]:+.2f}%')
    print(f'  Signal count: {row["signal_count"]}')
    print()

print('='*120)
print('🎯 CONFIDENCE INTERVAL CALIBRATION')
print('='*120)
print(f'90% CI coverage: {ci_90_coverage:.1f}% (target: ~90%)')
print(f'95% CI coverage: {ci_95_coverage:.1f}% (target: ~95%)')
print(f'99% CI coverage: {ci_99_coverage:.1f}% (target: ~99%)')
print()

# ============================================================================
# EXPORT RESULTS
# ============================================================================
timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
output_file = OUTPUT_DIR / f'supertrend_vs_baseline_{timestamp}.csv'

results.to_csv(output_file, index=False)
print(f'✅ Results exported to: {output_file}')
print()

# ============================================================================
# RECOMMENDATIONS
# ============================================================================
print('='*120)
print('📋 RECOMMENDATIONS')
print('='*120)

if len(results) == 2:
    st_row = results[results['strategy'] == 'SuperTrend (NEW)'].iloc[0]
    baseline_row = results[results['strategy'] == 'Baseline (SMA/EMA/ATR)'].iloc[0]
    
    if st_row['win_rate'] > baseline_row['win_rate']:
        print(f'✅ SuperTrend improves win rate by {st_row["win_rate"] - baseline_row["win_rate"]:.1f}%')
    else:
        print(f'⚠️ SuperTrend win rate is {baseline_row["win_rate"] - st_row["win_rate"]:.1f}% lower')
    
    if st_row['sharpe_ratio'] > baseline_row['sharpe_ratio']:
        print(f'✅ SuperTrend improves Sharpe ratio by {st_row["sharpe_ratio"] - baseline_row["sharpe_ratio"]:.2f}')
    else:
        print(f'⚠️ SuperTrend Sharpe ratio is {baseline_row["sharpe_ratio"] - st_row["sharpe_ratio"]:.2f} lower')
    
    if st_row['max_drawdown'] > baseline_row['max_drawdown']:
        print(f'✅ SuperTrend reduces drawdown by {abs(st_row["max_drawdown"] - baseline_row["max_drawdown"]):.2f}%')
    else:
        print(f'⚠️ SuperTrend drawdown is {abs(baseline_row["max_drawdown"] - st_row["max_drawdown"]):.2f}% worse')

print()
print('='*120)
print()

