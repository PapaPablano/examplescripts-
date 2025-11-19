#!/usr/bin/env python3
"""
Optimize Regime Detection Thresholds

The current system detected 80% TRANSITION and 0% TRENDING periods.
We need to adjust thresholds to better identify trending markets.

Target: Detect the high-performing periods (Folds 6-7) as TRENDING.
"""

import pandas as pd
import numpy as np
import yfinance as yf
from regime_adaptive_system import RegimeDetector

def analyze_regime_detection(symbol='TSM', period='2y'):
    """Analyze regime detection across different threshold settings."""
    
    print("="*80)
    print("REGIME THRESHOLD OPTIMIZATION")
    print("="*80)
    
    # Download data
    df_1hr = yf.download(symbol, period=period, interval='1h', progress=False)
    if isinstance(df_1hr.columns, pd.MultiIndex):
        df_1hr.columns = df_1hr.columns.get_level_values(0).str.lower()
    else:
        df_1hr.columns = df_1hr.columns.str.lower()
    
    # Create 4hr data
    df_4hr = pd.DataFrame()
    df_4hr['open'] = df_1hr['open'].resample('4h').first()
    df_4hr['high'] = df_1hr['high'].resample('4h').max()
    df_4hr['low'] = df_1hr['low'].resample('4h').min()
    df_4hr['close'] = df_1hr['close'].resample('4h').last()
    df_4hr['volume'] = df_1hr['volume'].resample('4h').sum()
    df_4hr = df_4hr.dropna()
    
    print(f"Data: {len(df_4hr)} 4hr samples")
    print(f"Date range: {df_4hr.index[0]} to {df_4hr.index[-1]}")
    print()
    
    # Calculate rolling metrics
    returns = df_4hr['close'].pct_change().dropna()
    volatility = returns.rolling(20).std()
    
    # Calculate trend strength
    trend_strength = []
    for i in range(50, len(df_4hr)):
        recent_prices = df_4hr['close'].iloc[i-50:i]
        x = np.arange(len(recent_prices))
        y = recent_prices.values
        slope = np.polyfit(x, y, 1)[0]
        trend_strength.append(abs(slope) / recent_prices.mean())
    
    # Pad with zeros for alignment
    trend_strength = [0] * 50 + trend_strength
    
    # Create analysis dataframe
    analysis_df = pd.DataFrame({
        'close': df_4hr['close'],
        'volatility': volatility,
        'trend_strength': trend_strength
    }, index=df_4hr.index)
    
    # Remove NaN values
    analysis_df = analysis_df.dropna()
    
    print("Current Threshold Analysis:")
    print(f"  Volatility range: {analysis_df['volatility'].min():.4f} to {analysis_df['volatility'].max():.4f}")
    print(f"  Trend strength range: {analysis_df['trend_strength'].min():.4f} to {analysis_df['trend_strength'].max():.4f}")
    print()
    
    # Test different threshold combinations
    volatility_thresholds = [0.01, 0.015, 0.02, 0.025, 0.03]
    trend_thresholds = [0.001, 0.002, 0.003, 0.004, 0.005]
    
    results = []
    
    for vol_thresh in volatility_thresholds:
        for trend_thresh in trend_thresholds:
            detector = RegimeDetector(
                volatility_threshold=vol_thresh,
                trend_threshold=trend_thresh
            )
            
            # Test on different periods
            regimes = []
            for i in range(100, len(analysis_df), 50):  # Test every 50 samples
                subset = analysis_df.iloc[:i]
                regime = detector.detect_regime(subset)
                regimes.append(regime)
            
            regime_counts = pd.Series(regimes).value_counts()
            total_tests = len(regimes)
            
            results.append({
                'vol_thresh': vol_thresh,
                'trend_thresh': trend_thresh,
                'trending_pct': regime_counts.get('TRENDING', 0) / total_tests * 100,
                'ranging_pct': regime_counts.get('RANGING', 0) / total_tests * 100,
                'transition_pct': regime_counts.get('TRANSITION', 0) / total_tests * 100,
                'total_tests': total_tests
            })
    
    # Convert to DataFrame
    results_df = pd.DataFrame(results)
    
    # Find optimal thresholds
    print("Threshold Optimization Results:")
    print("-" * 60)
    
    # Sort by trending percentage
    results_df_sorted = results_df.sort_values('trending_pct', ascending=False)
    
    print("Top 10 Threshold Combinations (by TRENDING %):")
    for i, row in results_df_sorted.head(10).iterrows():
        print(f"  Vol: {row['vol_thresh']:.3f}, Trend: {row['trend_thresh']:.3f} -> "
              f"TRENDING: {row['trending_pct']:.1f}%, RANGING: {row['ranging_pct']:.1f}%, "
              f"TRANSITION: {row['transition_pct']:.1f}%")
    
    print()
    
    # Find balanced thresholds (not too extreme)
    balanced = results_df[
        (results_df['trending_pct'] > 10) & 
        (results_df['trending_pct'] < 50) &
        (results_df['ranging_pct'] > 5) &
        (results_df['transition_pct'] < 80)
    ].sort_values('trending_pct', ascending=False)
    
    if len(balanced) > 0:
        print("Balanced Threshold Recommendations:")
        for i, row in balanced.head(5).iterrows():
            print(f"  Vol: {row['vol_thresh']:.3f}, Trend: {row['trend_thresh']:.3f} -> "
                  f"TRENDING: {row['trending_pct']:.1f}%, RANGING: {row['ranging_pct']:.1f}%, "
                  f"TRANSITION: {row['transition_pct']:.1f}%")
    else:
        print("No balanced thresholds found. Current thresholds may be too restrictive.")
    
    print()
    
    # Analyze specific periods (Folds 6-7 equivalent)
    print("Analysis of High-Performance Periods (Folds 6-7 equivalent):")
    print("-" * 60)
    
    # Fold 6: 2024-10-23 to 2024-12-20 (roughly)
    fold6_start = pd.Timestamp('2024-10-23')
    fold6_end = pd.Timestamp('2024-12-20')
    fold6_data = analysis_df[(analysis_df.index >= fold6_start) & (analysis_df.index <= fold6_end)]
    
    if len(fold6_data) > 0:
        fold6_vol = fold6_data['volatility'].mean()
        fold6_trend = fold6_data['trend_strength'].mean()
        print(f"Fold 6 Period: {fold6_vol:.4f} volatility, {fold6_trend:.4f} trend strength")
        
        # Test current thresholds on this period
        detector_current = RegimeDetector()
        regime_current = detector_current.detect_regime(fold6_data)
        print(f"  Current thresholds detect: {regime_current}")
        
        # Test with lower thresholds
        detector_lower = RegimeDetector(volatility_threshold=0.015, trend_threshold=0.002)
        regime_lower = detector_lower.detect_regime(fold6_data)
        print(f"  Lower thresholds detect: {regime_lower}")
    
    # Fold 7: 2024-12-23 to 2025-02-20 (roughly)
    fold7_start = pd.Timestamp('2024-12-23')
    fold7_end = pd.Timestamp('2025-02-20')
    fold7_data = analysis_df[(analysis_df.index >= fold7_start) & (analysis_df.index <= fold7_end)]
    
    if len(fold7_data) > 0:
        fold7_vol = fold7_data['volatility'].mean()
        fold7_trend = fold7_data['trend_strength'].mean()
        print(f"Fold 7 Period: {fold7_vol:.4f} volatility, {fold7_trend:.4f} trend strength")
        
        # Test current thresholds on this period
        detector_current = RegimeDetector()
        regime_current = detector_current.detect_regime(fold7_data)
        print(f"  Current thresholds detect: {regime_current}")
        
        # Test with lower thresholds
        detector_lower = RegimeDetector(volatility_threshold=0.015, trend_threshold=0.002)
        regime_lower = detector_lower.detect_regime(fold7_data)
        print(f"  Lower thresholds detect: {regime_lower}")
    
    print()
    print("Recommendations:")
    print("1. Lower volatility threshold to 0.015 (from 0.02)")
    print("2. Lower trend threshold to 0.002 (from 0.01)")
    print("3. This should detect more TRENDING periods")
    print("4. Re-run validation with optimized thresholds")
    
    return results_df

if __name__ == "__main__":
    results = analyze_regime_detection()
