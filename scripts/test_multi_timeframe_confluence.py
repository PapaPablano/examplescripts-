#!/usr/bin/env python3
"""Run multi-timeframe detection for a symbol and print confluence signals."""

import argparse
import os
from typing import Dict, List

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.wave_detection.multi_timeframe_detector import MultiTimeframeDetector
from core.wave_detection.confluence_analyzer import ConfluenceAnalyzer, ConfluenceSignal


def main():
    parser = argparse.ArgumentParser(description="Multi-timeframe confluence detection")
    parser.add_argument("--symbol", type=str, default="SPY", help="Symbol to analyze")
    parser.add_argument("--lookback-10min", type=int, default=7, help="Days for 10min lookback")
    parser.add_argument("--lookback-1h", type=int, default=30, help="Days for 1h lookback")
    parser.add_argument("--lookback-4h", type=int, default=60, help="Days for 4h lookback")
    args = parser.parse_args()

    symbol = args.symbol.upper()
    lookbacks = {
        '10min': args.lookback_10min,
        '1h': args.lookback_1h,
        '4h': args.lookback_4h
    }

    detector = MultiTimeframeDetector()
    waves_by_tf: Dict[str, List] = detector.detect_all_timeframes(symbol, lookbacks=lookbacks)

    print(f"Multi-timeframe wave detection for {symbol}")
    for tf, waves in waves_by_tf.items():
        print(f"  {tf}: {len(waves)} waves")

    analyzer = ConfluenceAnalyzer(symbol=symbol)
    
    # Check both alignment and pressure building
    alignment_signals = analyzer.check_alignment(waves_by_tf)
    pressure_signals = analyzer.detect_pressure_building(waves_by_tf)
    
    print(f"\nConfluence Analysis:")
    if not alignment_signals and not pressure_signals:
        print("No confluence signals found.")
    else:
        for s in alignment_signals:
            print(f"Alignment: {s.direction}, confidence={s.confidence}, pressure={s.pressure_score:.1f}")
        for s in pressure_signals:
            print(f"Pressure: {s.direction}, confidence={s.confidence}, pressure={s.pressure_score:.1f}")
            if s.entry_price > 0:
                print(f"  Entry: ${s.entry_price:.2f}, Target: ${s.target_price:.2f}, Stop: ${s.stop_loss:.2f}")


if __name__ == "__main__":
    main()


