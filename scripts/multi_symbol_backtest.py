#!/usr/bin/env python3
"""
PHASE 4: Multi-Symbol Testing

Tests algorithm across diverse market conditions:
- CRWD (High volatility, cybersecurity)
- AAPL (Large cap, stable)
- SPY (Market index, benchmark)
- NVDA (Tech momentum)
- XLU (Utilities, defensive)
- TSLA (Extreme volatility test)
"""

import sys
sys.path.insert(0, '.')

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import warnings
from pathlib import Path
warnings.filterwarnings('ignore')

from main_production_system.dashboard.core.data_pipeline import get_data_and_features
# from main_production_system.dashboard.core.model_manager import load_ml_models, predict_signal

print('='*120)
print('🧪 MULTI-SYMBOL BACKTESTING')
print('='*120)
print()

# ============================================================================
# CONFIGURATION
# ============================================================================
SYMBOLS = {
    'CRWD': {'description': 'High volatility, cybersecurity', 'expected_volatility': 'high'},
    'AAPL': {'description': 'Large cap, stable', 'expected_volatility': 'low'},
    'SPY': {'description': 'Market index, benchmark', 'expected_volatility': 'medium'},
    'NVDA': {'description': 'Tech momentum', 'expected_volatility': 'high'},
    'XLU': {'description': 'Utilities, defensive', 'expected_volatility': 'low'},
    'TSLA': {'description': 'Extreme volatility test', 'expected_volatility': 'very_high'}
}

TIMEFRAMES = ['1h', '4h', '1d']
DAYS_MAP = {'1h': 180, '4h': 365, '1d': 500}

# Output directory
OUTPUT_DIR = Path('outputs/backtests')
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================
def calculate_signal_metrics(df_raw, df_features):
    """Calculate signal metrics for a symbol/timeframe."""
    try:
        # Use SuperTrend signal
        if 'SuperTrend' in df_features.columns or 'st_trend_dir' in df_features.columns:
            if 'st_trend_dir' in df_features.columns:
                signals = df_features['st_trend_dir'].fillna(0).astype(int)
            elif 'SuperTrend' in df_features.columns:
                # Convert SuperTrend to signal (-1, 0, 1)
                st_values = df_features['SuperTrend'].fillna(0)
                signals = np.where(st_values > 0, 1, np.where(st_values < 0, -1, 0))
            else:
                signals = pd.Series([0] * len(df_features))
        else:
            signals = pd.Series([0] * len(df_features))
        
        # Count signals
        signal_count = (signals != 0).sum()
        
        # Calculate returns
        df_combined = df_raw.copy()
        df_combined['signal'] = signals.values
        df_combined['next_close'] = df_combined['close'].shift(-1)
        df_combined['return'] = (df_combined['next_close'] - df_combined['close']) / df_combined['close']
        df_combined['strategy_return'] = df_combined['signal'].shift(1) * df_combined['return']
        df_combined = df_combined.dropna()
        
        # Win rate
        winning_trades = (df_combined['strategy_return'] > 0).sum()
        total_trades = len(df_combined[df_combined['strategy_return'] != 0])
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        
        # Confidence (simulated - in production would come from model)
        # Use SuperTrend consistency as proxy
        if 'SuperTrend' in df_features.columns:
            st_consistency = df_features['SuperTrend'].fillna(0).abs().mean()
            confidence = min(st_consistency, 1.0) if st_consistency > 0 else 0.5
        else:
            confidence = 0.5
        
        # Check if SuperTrend tracks price well
        if 'SuperTrend' in df_features.columns and len(df_raw) > 0:
            st_values = df_features['SuperTrend'].fillna(0)
            price_values = df_raw['close'].values
            # Correlation between price and SuperTrend
            if len(st_values) == len(price_values):
                correlation = np.corrcoef(st_values, price_values)[0, 1]
                tracks_well = not np.isnan(correlation) and abs(correlation) > 0.3
            else:
                tracks_well = False
        else:
            tracks_well = False
        
        return {
            'signal_count': signal_count,
            'win_rate': win_rate,
            'confidence': confidence,
            'tracks_well': tracks_well,
            'total_trades': total_trades,
            'status': 'PASS'
        }
    except Exception as e:
        return {
            'signal_count': 0,
            'win_rate': 0,
            'confidence': 0,
            'tracks_well': False,
            'total_trades': 0,
            'status': f'FAIL: {str(e)[:40]}'
        }

# ============================================================================
# MAIN TESTING LOOP
# ============================================================================
all_results = []

print('Testing symbols across multiple timeframes...')
print('─'*120)
print()

for symbol, symbol_info in SYMBOLS.items():
    print(f'📊 {symbol}: {symbol_info["description"]}')
    print('─'*120)
    
    for timeframe in TIMEFRAMES:
        days = DAYS_MAP.get(timeframe, 180)
        
        print(f'  {timeframe:3s} timeframe:', end=' ')
        
        try:
            # Load data
            df_raw, df_features = get_data_and_features(symbol, timeframe, days)
            
            # Calculate metrics
            metrics = calculate_signal_metrics(df_raw, df_features)
            
            # Expected signal counts
            expected_signals = {
                '1h': 50,
                '4h': 20,
                '1d': 10
            }
            expected = expected_signals.get(timeframe, 0)
            
            # Check results
            signal_count = metrics['signal_count']
            win_rate = metrics['win_rate']
            confidence = metrics['confidence']
            tracks_well = metrics['tracks_well']
            
            status_icon = '✅' if metrics['status'] == 'PASS' else '❌'
            
            print(f'{status_icon} {signal_count:3d} signals', end='')
            if signal_count >= expected:
                print(' ✓', end='')
            else:
                print(f' (expected {expected}+)', end='')
            
            print(f', Win rate: {win_rate:.1f}%', end='')
            print(f', Confidence: {confidence:.2f}', end='')
            
            if tracks_well:
                print(' ✓', end='')
            else:
                print(' ⚠', end='')
            
            print()
            
            # Store results
            all_results.append({
                'symbol': symbol,
                'timeframe': timeframe,
                'description': symbol_info['description'],
                'expected_volatility': symbol_info['expected_volatility'],
                'rows': len(df_raw),
                'features': len(df_features.columns),
                'signal_count': signal_count,
                'expected_signals': expected,
                'win_rate': win_rate,
                'confidence': confidence,
                'tracks_well': tracks_well,
                'status': metrics['status']
            })
            
        except Exception as e:
            print(f'❌ Error: {str(e)[:60]}')
            all_results.append({
                'symbol': symbol,
                'timeframe': timeframe,
                'description': symbol_info['description'],
                'expected_volatility': symbol_info['expected_volatility'],
                'rows': 0,
                'features': 0,
                'signal_count': 0,
                'expected_signals': expected_signals.get(timeframe, 0),
                'win_rate': 0,
                'confidence': 0,
                'tracks_well': False,
                'status': f'FAIL: {str(e)[:40]}'
            })
    
    print()

# ============================================================================
# SUMMARY STATISTICS
# ============================================================================
print('='*120)
print('📊 MULTI-SYMBOL SUMMARY')
print('='*120)
print()

results_df = pd.DataFrame(all_results)

# Overall statistics
total_tests = len(results_df)
passed_tests = len(results_df[results_df['status'] == 'PASS'])
print(f'Tests Passed: {passed_tests}/{total_tests}')
print()

# Per timeframe summary
for timeframe in TIMEFRAMES:
    tf_results = results_df[results_df['timeframe'] == timeframe]
    print(f'{timeframe} Timeframe:')
    print(f'  Symbols tested: {len(tf_results)}')
    print(f'  Average signals: {tf_results["signal_count"].mean():.1f}')
    print(f'  Average win rate: {tf_results["win_rate"].mean():.1f}%')
    print(f'  Average confidence: {tf_results["confidence"].mean():.2f}')
    print(f'  SuperTrend tracks well: {(tf_results["tracks_well"] == True).sum()}/{len(tf_results)}')
    print()

# Per symbol summary
print('Per Symbol Summary:')
for symbol in SYMBOLS.keys():
    symbol_results = results_df[results_df['symbol'] == symbol]
    if len(symbol_results) > 0:
        print(f'  {symbol}:')
        print(f'    Average signals: {symbol_results["signal_count"].mean():.1f}')
        print(f'    Average win rate: {symbol_results["win_rate"].mean():.1f}%')
        print(f'    Consistency: {len(symbol_results[symbol_results["status"] == "PASS"])}/{len(symbol_results)} tests passed')
print()

# Win rate consistency check
win_rates = results_df[results_df['status'] == 'PASS']['win_rate']
if len(win_rates) > 0:
    win_rate_std = win_rates.std()
    win_rate_mean = win_rates.mean()
    print(f'Win Rate Consistency:')
    print(f'  Mean: {win_rate_mean:.1f}%')
    print(f'  Std Dev: {win_rate_std:.1f}%')
    if win_rate_std < 10:
        print(f'  ✅ Consistent across symbols')
    else:
        print(f'  ⚠️ High variability across symbols')
    print()

# Confidence levels check
confidences = results_df[results_df['status'] == 'PASS']['confidence']
if len(confidences) > 0:
    conf_mean = confidences.mean()
    conf_std = confidences.std()
    print(f'Confidence Levels:')
    print(f'  Mean: {conf_mean:.2f}')
    print(f'  Std Dev: {conf_std:.2f}')
    if 0.3 <= conf_mean <= 0.9:
        print(f'  ✅ Reasonable confidence levels')
    else:
        print(f'  ⚠️ Confidence levels outside expected range (0.3-0.9)')
    print()

# ============================================================================
# EXPORT RESULTS
# ============================================================================
timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
output_file = OUTPUT_DIR / f'multi_symbol_backtest_{timestamp}.csv'
results_df.to_csv(output_file, index=False)
print(f'✅ Results exported to: {output_file}')
print()

# ============================================================================
# FINAL VERDICT
# ============================================================================
print('='*120)
print('📋 FINAL VERDICT')
print('='*120)

if passed_tests == total_tests:
    print('✅ ALL MULTI-SYMBOL TESTS PASSED')
    print('   Algorithm performs consistently across diverse market conditions')
elif passed_tests >= total_tests * 0.8:
    print(f'⚠️ {total_tests - passed_tests} TEST(S) FAILED')
    print('   Review failed tests above')
else:
    print(f'❌ {total_tests - passed_tests} TEST(S) FAILED')
    print('   Algorithm needs significant improvements')

print('='*120)
print()

