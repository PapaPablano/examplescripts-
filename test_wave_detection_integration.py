#!/usr/bin/env python3
"""Integration test for Wave Pattern Recognition System.

This script tests the complete wave detection pipeline with real market data
and generates visualizations to validate the system functionality.
"""

import os
import sys
import logging
from datetime import datetime, timedelta
from typing import List

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.wave_pattern_recognition import (
    WaveDetector,
    WaveFeatureExtractor,
    PatternMatcher,
    save_waves_to_parquet
)
from core.wave_models import Wave, WaveDirection
import argparse
from src.option_analysis.data_providers import DataProviderManager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def fetch_4h_data_yahoo(symbol: str, days: int = 90) -> pd.DataFrame:
    """Fetch hourly data from Yahoo Finance and resample to 4h bars.
    This is a test-only workaround until provider 4h mapping is fixed.
    """
    try:
        import yfinance as yf
    except Exception as e:
        logger.error(f"yfinance not available: {e}")
        raise

    ticker = yf.Ticker(symbol)

    end_date = pd.Timestamp.utcnow().tz_convert('UTC').tz_convert('America/New_York')
    start_date = end_date - pd.Timedelta(days=days)

    # Yahoo hourly data: use 60d window for reliable 1h granularity
    df = ticker.history(period='60d', interval='1h')

    if df is None or df.empty:
        raise RuntimeError(f"Yahoo returned no hourly data for {symbol}")

    if not isinstance(df.index, pd.DatetimeIndex):
        df.index = pd.to_datetime(df.index)
    # Ensure timezone-aware in NY time to match Yahoo index
    if df.index.tz is None:
        df.index = df.index.tz_localize('America/New_York')

    # Resample to 4-hour bars
    df_4h = df.resample('4h').agg({
        'Open': 'first',
        'High': 'max',
        'Low': 'min',
        'Close': 'last',
        'Volume': 'sum'
    }).dropna()

    # Rename to expected schema
    df_4h = df_4h.rename(columns={
        'Open': 'open',
        'High': 'high',
        'Low': 'low',
        'Close': 'close',
        'Volume': 'volume'
    })

    # Filter to requested window if needed
    df_4h = df_4h[(df_4h.index >= start_date) & (df_4h.index <= end_date)]

    logger.info(f"Yahoo: Fetched {len(df_4h)} true 4h candles for {symbol}")
    return df_4h


def fetch_symbol_data(symbol: str, days: int = 90) -> pd.DataFrame:
    """Fetch 4h data via DataProviderManager (production path)."""
    logger.info(f"Fetching {symbol} 4h via DataProviderManager")
    try:
        provider_manager = DataProviderManager()
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        data = provider_manager.fetch(symbol=symbol, start=start_date, end=end_date, interval="4h")
        if data is None or data.empty:
            logger.error(f"Failed to fetch {symbol} data")
            return None
        if 'timestamp' in data.columns:
            data = data.set_index('timestamp')
        if not isinstance(data.index, pd.DatetimeIndex):
            data.index = pd.to_datetime(data.index)
        logger.info(f"Fetched {len(data)} 4-hour candles for {symbol}")
        return data
    except Exception as e:
        logger.error(f"ProviderManager fetch failed: {e}")
        return None


def create_wave_visualization(
    data: pd.DataFrame,
    waves: List[Wave],
    output_path: str = "outputs/wave_detection",
    symbol: str = "SYMBOL"
) -> str:
    """Create visualization of detected waves.
    
    Args:
        data: OHLCV data
        waves: List of detected waves
        output_path: Output directory for visualization
        
    Returns:
        Path to saved chart
    """
    os.makedirs(output_path, exist_ok=True)
    
    # Create figure
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(15, 10), height_ratios=[3, 1])
    
    # Plot price data
    ax1.plot(data.index, data['close'], 'b-', linewidth=1, alpha=0.7, label='Close Price')
    
    # Color-code waves
    colors = ['red', 'green', 'blue', 'orange', 'purple', 'brown', 'pink', 'gray']
    
    for i, wave in enumerate(waves):
        color = colors[i % len(colors)]
        
        # Highlight wave period
        ax1.axvspan(
            wave.start_time, wave.end_time, 
            alpha=0.2, color=color, 
            label=f'Wave {i+1} ({wave.direction.value})'
        )
        
        # Mark peak and trough
        ax1.scatter(wave.start_time, wave.start_price, 
                   color=color, s=50, marker='o', zorder=5)
        ax1.scatter(wave.end_time, wave.end_price, 
                   color=color, s=50, marker='s', zorder=5)
        
        # Add wave info text
        mid_time = wave.start_time + (wave.end_time - wave.start_time) / 2
        ax1.text(mid_time, wave.peak_price, 
                f'W{i+1}\n{wave.duration_hours}h\n{wave.amplitude:.2f}',
                ha='center', va='bottom', fontsize=8, color=color)
    
    ax1.set_title(f'{symbol} 4-Hour Wave Detection Results', fontsize=16, fontweight='bold')
    ax1.set_ylabel('Price ($)', fontsize=12)
    ax1.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
    ax1.grid(True, alpha=0.3)
    
    # Format x-axis
    ax1.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
    ax1.xaxis.set_major_locator(mdates.WeekdayLocator())
    plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45)
    
    # Plot volume
    ax2.bar(data.index, data['volume'], alpha=0.6, color='lightblue')
    ax2.set_ylabel('Volume', fontsize=12)
    ax2.set_xlabel('Date', fontsize=12)
    ax2.grid(True, alpha=0.3)
    
    # Format x-axis
    ax2.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
    ax2.xaxis.set_major_locator(mdates.WeekdayLocator())
    plt.setp(ax2.xaxis.get_majorticklabels(), rotation=45)
    
    plt.tight_layout()
    
    # Save chart
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    chart_path = os.path.join(output_path, f"{symbol}_4h_wave_chart_{timestamp}.png")
    plt.savefig(chart_path, dpi=300, bbox_inches='tight')
    plt.close()
    
    logger.info(f"Wave visualization saved to {chart_path}")
    return chart_path


def create_wave_summary_report(
    waves: List[Wave],
    output_path: str = "outputs/wave_detection",
    symbol: str = "SYMBOL"
) -> str:
    """Create summary report of detected waves.
    
    Args:
        waves: List of detected waves
        output_path: Output directory for report
        
    Returns:
        Path to saved report
    """
    os.makedirs(output_path, exist_ok=True)
    
    # Create summary data
    summary_data = []
    for i, wave in enumerate(waves):
        summary_data.append({
            'Wave_ID': i + 1,
            'Start_Time': wave.start_time.strftime('%Y-%m-%d %H:%M'),
            'End_Time': wave.end_time.strftime('%Y-%m-%d %H:%M'),
            'Duration_Hours': wave.duration_hours,
            'Duration_4H_Candles': wave.duration_4h_candles,
            'Start_Price': round(wave.start_price, 2),
            'End_Price': round(wave.end_price, 2),
            'Peak_Price': round(wave.peak_price, 2),
            'Trough_Price': round(wave.trough_price, 2),
            'Amplitude': round(wave.amplitude, 2),
            'Amplitude_Normalized': round(wave.amplitude_normalized, 4),
            'Direction': wave.direction.value,
            'Momentum': round(wave.momentum, 4),
            'Price_Change_Pct': round((wave.end_price - wave.start_price) / wave.start_price * 100, 2),
            'Is_Complete': wave.is_complete
        })
    
    # Create DataFrame
    summary_df = pd.DataFrame(summary_data)
    
    # Save to CSV
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = os.path.join(output_path, f"{symbol}_4h_wave_summary_{timestamp}.csv")
    summary_df.to_csv(csv_path, index=False)
    
    # Create JSON summary
    json_summary = {
        'detection_timestamp': datetime.now().isoformat(),
        'total_waves': len(waves),
        'complete_waves': sum(1 for w in waves if w.is_complete),
        'direction_distribution': {
            'up': sum(1 for w in waves if w.direction == WaveDirection.UP),
            'down': sum(1 for w in waves if w.direction == WaveDirection.DOWN),
            'sideways': sum(1 for w in waves if w.direction == WaveDirection.SIDEWAYS)
        },
        'duration_stats': {
            'avg_hours': float(np.mean([w.duration_hours for w in waves])),
            'min_hours': int(np.min([w.duration_hours for w in waves])),
            'max_hours': int(np.max([w.duration_hours for w in waves]))
        },
        'amplitude_stats': {
            'avg': float(np.mean([w.amplitude for w in waves])),
            'min': float(np.min([w.amplitude for w in waves])),
            'max': float(np.max([w.amplitude for w in waves]))
        }
    }
    
    import json
    json_path = os.path.join(output_path, f"{symbol}_4h_wave_summary_{timestamp}.json")
    with open(json_path, 'w') as f:
        json.dump(json_summary, f, indent=2)
    
    logger.info(f"Wave summary saved to {csv_path} and {json_path}")
    return csv_path


def test_wave_feature_extraction(waves: List[Wave], data: pd.DataFrame) -> None:
    """Test wave feature extraction.
    
    Args:
        waves: List of detected waves
        data: OHLCV data
    """
    logger.info("Testing wave feature extraction")
    
    extractor = WaveFeatureExtractor()
    
    for i, wave in enumerate(waves[:3]):  # Test first 3 waves
        logger.info(f"Extracting features for wave {i+1}")
        
        features = extractor.extract_all_features(wave, data)
        
        logger.info(f"Wave {i+1} features: {len(features)} features extracted")
        logger.info(f"Sample features: {dict(list(features.items())[:5])}")


def test_pattern_matching(waves: List[Wave]) -> None:
    """Test pattern matching functionality.
    
    Args:
        waves: List of detected waves
    """
    logger.info("Testing pattern matching")
    
    if len(waves) < 2:
        logger.warning("Not enough waves for pattern matching test")
        return
    
    matcher = PatternMatcher()
    
    # Test similarity calculation
    similarity = matcher.calculate_similarity(waves[0], waves[1])
    logger.info(f"Similarity between wave 1 and 2: {similarity:.4f}")
    
    # Test pattern matching
    if len(waves) >= 3:
        similar_patterns = matcher.find_similar_patterns(
            waves[0], waves[1:], top_n=3
        )
        
        logger.info(f"Found {len(similar_patterns)} similar patterns to wave 1")
        for i, (wave, sim) in enumerate(similar_patterns):
            logger.info(f"  Pattern {i+1}: similarity = {sim:.4f}")


def main():
    """Main test function."""
    logger.info("Starting Wave Pattern Recognition Integration Test")

    parser = argparse.ArgumentParser(description="Wave Detection Integration Test")
    parser.add_argument("--symbol", type=str, default="SPY", help="Symbol to analyze (default: SPY)")
    parser.add_argument("--days", type=int, default=90, help="Lookback window in days (default: 90)")
    parser.add_argument("--prominence", type=float, default=0.015, help="Prominence threshold (default: 0.015)")
    args = parser.parse_args()
    
    # Fetch data
    symbol = args.symbol.upper()
    data = fetch_symbol_data(symbol=symbol, days=args.days)
    if data is None:
        logger.error("Failed to fetch data, exiting")
        return
    
    logger.info(f"Data shape: {data.shape}")
    logger.info(f"Date range: {data.index.min()} to {data.index.max()}")
    
    # Initialize wave detector
    detector = WaveDetector(
        prominence=args.prominence,  # configurable prominence threshold
        distance=4,        # Minimum 4 periods between peaks/troughs
        min_wave_duration=8,  # Minimum 2 4h candles
        max_wave_duration=240,  # Maximum 60 4h candles
        smooth_prices=True
    )
    
    # Detect waves
    logger.info("Starting wave detection")
    waves = detector.detect_waves(data['close'], ohlcv_data=data)
    
    if not waves:
        logger.error("No waves detected!")
        return
    
    logger.info(f"Detected {len(waves)} waves")
    
    # Validate waves
    valid_waves = [w for w in waves if w.is_complete]
    logger.info(f"Valid complete waves: {len(valid_waves)}")
    
    # Test feature extraction
    test_wave_feature_extraction(valid_waves, data)
    
    # Test pattern matching
    test_pattern_matching(valid_waves)
    
    # Create visualizations
    chart_path = create_wave_visualization(data, valid_waves, symbol=symbol)
    summary_path = create_wave_summary_report(valid_waves, symbol=symbol)
    
    # Save waves to Parquet
    waves_path = save_waves_to_parquet(valid_waves, symbol, "data/engineered/waves")
    
    # Print summary
    print("\n" + "="*60)
    print("WAVE DETECTION INTEGRATION TEST RESULTS")
    print("="*60)
    print(f"Data period: {data.index.min()} to {data.index.max()}")
    print(f"Total 4h candles: {len(data)}")
    print(f"Waves detected: {len(waves)}")
    print(f"Complete waves: {len(valid_waves)}")
    print(f"Chart saved: {chart_path}")
    print(f"Summary saved: {summary_path}")
    print(f"Waves saved: {waves_path}")
    print("="*60)
    
    logger.info("Integration test completed successfully!")


if __name__ == "__main__":
    main()
