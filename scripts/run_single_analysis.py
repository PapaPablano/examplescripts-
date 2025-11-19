#!/usr/bin/env python3
"""
Single-symbol analysis runner for EnhancedWaveDetector.
"""

from __future__ import annotations

import argparse

from core.wave_detection.enhanced_wave_detector import EnhancedWaveDetector
from tests.utils import load_data, save_waves_to_csv


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--symbol', default='SPY')
    parser.add_argument('--timeframe', default='1h')
    parser.add_argument('--days', type=int, default=30)
    args = parser.parse_args()

    # Load data
    df = load_data(args.symbol, args.timeframe, days=args.days)
    print(f"Loaded {len(df)} bars for {args.symbol} {args.timeframe}")

    # Detect waves
    detector = EnhancedWaveDetector()
    waves = detector.detect_waves_enhanced(df, timeframe=args.timeframe)

    # Report
    print(f"\nDetected {len(waves)} waves")
    print(f"Features per wave: {len(waves[0]['features']) if waves else 0}")

    # Save results
    out_path = f"output/{args.symbol}_{args.timeframe}_waves.csv"
    save_waves_to_csv(waves, out_path)
    print(f"Results saved to {out_path}")


if __name__ == '__main__':
    main()


