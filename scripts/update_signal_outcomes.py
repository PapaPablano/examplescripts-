#!/usr/bin/env python3
"""
Background updater for signal outcomes.

Checks open signals from SQLite and updates status to win/loss when targets
or stops are hit, using the DataProviderManager to fetch latest prices.

Run:
    python3 scripts/update_signal_outcomes.py
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta

import pandas as pd

from core.wave_detection.signal_tracker import SignalTracker
from src.option_analysis.data_providers import DataProviderManager


def fetch_latest_close(provider: DataProviderManager, symbol: str) -> float | None:
    """Fetch latest close price using a short recent window on 10min data."""
    end = datetime.now()
    start = end - timedelta(days=2)
    try:
        df = provider.fetch(symbol=symbol, start=start, end=end, interval="10min")
    except Exception:
        # Fallback to 1h
        df = provider.fetch(symbol=symbol, start=start, end=end, interval="1h")

    if df is None or df.empty:
        return None
    if "timestamp" in df.columns:
        df = df.set_index("timestamp")
    if not isinstance(df.index, pd.DatetimeIndex):
        df.index = pd.to_datetime(df.index)
    return float(df["close"].iloc[-1])


def main() -> None:
    tracker = SignalTracker()
    provider = DataProviderManager()

    while True:
        df_all = tracker.get_all_signals()
        df_open = df_all[df_all["status"] == "open"] if not df_all.empty else pd.DataFrame()

        if df_open.empty:
            time.sleep(300)
            continue

        for _, sig in df_open.iterrows():
            symbol = str(sig["symbol"]) if "symbol" in sig else None
            if not symbol:
                continue
            price = fetch_latest_close(provider, symbol)
            if price is None:
                continue

            direction = str(sig["direction"]).lower()
            target = float(sig["target_price"]) if sig["target_price"] is not None else None
            stop = float(sig["stop_loss"]) if sig["stop_loss"] is not None else None

            if direction == "bullish":
                if target is not None and price >= target:
                    tracker.update_signal_outcome(int(sig["id"]), current_price=price, status="win")
                    print(f"✅ Signal {sig['id']} HIT TARGET at {price}")
                elif stop is not None and price <= stop:
                    tracker.update_signal_outcome(int(sig["id"]), current_price=price, status="loss")
                    print(f"❌ Signal {sig['id']} HIT STOP at {price}")
            else:
                if target is not None and price <= target:
                    tracker.update_signal_outcome(int(sig["id"]), current_price=price, status="win")
                    print(f"✅ Signal {sig['id']} HIT TARGET at {price}")
                elif stop is not None and price >= stop:
                    tracker.update_signal_outcome(int(sig["id"]), current_price=price, status="loss")
                    print(f"❌ Signal {sig['id']} HIT STOP at {price}")

        time.sleep(300)  # 5 minutes


if __name__ == "__main__":
    main()


