#!/usr/bin/env python3
"""
Run a historical backtest of wave detection.

Usage:
    python3 scripts/backtest_waves.py --symbol SPY --start 2024-01-01 --end 2024-12-31
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
from typing import List

import pandas as pd

from core.wave_detection.wave_backtester import WaveBacktester, WaveLike
from core.wave_pattern_recognition import WaveDetector


@dataclass
class SimpleWaveAdapter:
    """Adapter to attach timeframe to waves and expose required fields."""

    inner: any
    timeframe: str

    @property
    def direction(self):
        d = getattr(self.inner, "direction", "up")
        return d.value if hasattr(d, "value") else str(d)

    @property
    def end_time(self):
        return getattr(self.inner, "end_time")

    @property
    def end_price(self):
        return float(getattr(self.inner, "end_price", 0.0))

    @property
    def amplitude(self):
        return float(getattr(self.inner, "amplitude", 0.0))


class SimpleDetector:
    """Detector that takes a DataFrame and returns waves for one timeframe.

    It conforms to the `detect_all_timeframes(df)` interface expected by WaveBacktester
    by returning a flat list of waves tagged with timeframe.
    """

    def __init__(self, timeframe: str = "4h") -> None:
        self.timeframe = timeframe
        self.detector = WaveDetector(timeframe=timeframe)

    def detect_all_timeframes(self, df: pd.DataFrame) -> List[WaveLike]:
        waves = self.detector.detect_waves(df["close"], ohlcv_data=df, min_quality=0.0)
        adapted = [SimpleWaveAdapter(w, self.timeframe) for w in waves]
        return adapted


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--timeframe", default="4h")
    args = parser.parse_args()

    detector = SimpleDetector(timeframe=args.timeframe)
    backtester = WaveBacktester(detector=detector)

    print(f"Running backtest on {args.symbol} [{args.timeframe}]...")
    res = backtester.backtest_waves(symbol=args.symbol, start_date=args.start, end_date=args.end)

    print("\n=== BACKTEST RESULTS ===")
    print(f"Symbol: {res.results['symbol']}")
    print(f"Total Waves: {res.results['total_waves']}")
    print(f"Accurate Waves: {res.results['accurate_waves']}")
    print(f"Accuracy Rate: {res.results.get('accuracy_rate', 0.0):.1f}%")
    print(f"Direction Accuracy: {res.results.get('direction_accuracy_rate', 0.0):.1f}%")
    print(f"Avg Profit (heuristic): {res.results.get('avg_profit', 0.0):.4f}")
    print("\nBy Timeframe:")
    for tf, stats in res.results["by_timeframe"].items():
        print(
            f"  {tf}: {stats['accuracy']:.1f}% accuracy, "
            f"{stats['direction_accuracy']:.1f}% dir-acc, "
            f"avg_profit={stats['avg_profit']:.4f}"
        )


if __name__ == "__main__":
    main()


