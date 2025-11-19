#!/usr/bin/env python3
"""
Production script for monitoring a single symbol.
Optimized for real-time use with minimal API calls.
"""

from __future__ import annotations

import argparse
import time
from datetime import datetime

from core.wave_detection.multi_timeframe_detector import MultiTimeframeDetector
from core.wave_detection.confluence_analyzer import ConfluenceAnalyzer


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--symbol', type=str, required=True)
    parser.add_argument('--refresh-interval', type=int, default=600,
                        help='Seconds between checks (default: 10 minutes)')
    args = parser.parse_args()

    detector = MultiTimeframeDetector()

    print(f"\U0001F30A Wave Confluence Monitor - {args.symbol}")
    print(f"Checking every {args.refresh_interval} seconds")
    print("-" * 60)

    while True:
        try:
            # Detect waves across all timeframes
            waves = detector.detect_all_timeframes(args.symbol)

            # Analyze confluence
            analyzer = ConfluenceAnalyzer(args.symbol)
            signals = analyzer.detect_confluence_flexible(waves)

            # Display results
            print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]")
            print(f"  10min: {len(waves.get('10min', []))} waves")
            print(f"  1h:    {len(waves.get('1h', []))} waves")
            print(f"  4h:    {len(waves.get('4h', []))} waves")

            if signals:
                for sig in signals:
                    print(f"\n  \U0001F525 CONFLUENCE SIGNAL! \U0001F525")
                    print(f"  Direction: {sig.direction}")
                    print(f"  Confidence: {getattr(sig, 'confidence', 0)}%")
                    print(f"  Pressure Score: {getattr(sig, 'pressure_score', 0.0):.1f}")
                    print(f"  Entry: ${getattr(sig, 'entry_price', 0.0):.2f}")
                    print(f"  Target: ${getattr(sig, 'target_price', 0.0):.2f}")
                    print(f"  Stop: ${getattr(sig, 'stop_loss', 0.0):.2f}")
                    tfa = getattr(sig, 'timeframes_aligned', [])
                    print(f"  Timeframes: {', '.join(tfa)}")
                    # Optional: notification hook here
            else:
                print("  No confluence detected")

            # Wait before next check
            time.sleep(args.refresh_interval)

        except KeyboardInterrupt:
            print("\n\nMonitoring stopped.")
            break
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(60)  # Wait 1 minute on error


if __name__ == '__main__':
    main()


