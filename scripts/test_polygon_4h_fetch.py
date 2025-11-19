#!/usr/bin/env python3
"""Quick test to fetch SPY 4h bars from Polygon and report count."""

import os
from datetime import datetime, timedelta

import pandas as pd

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.option_analysis.data_providers import DataProviderManager


def main():
    symbol = os.getenv("TEST_SYMBOL", "SPY")
    days = int(os.getenv("TEST_DAYS", "60"))

    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)

    dpm = DataProviderManager()
    df = dpm.fetch(symbol=symbol, start=start_date, end=end_date, interval="4h")

    if df is None or df.empty:
        print("Polygon 4h fetch returned no data")
        return

    # Normalize index
    if 'timestamp' in df.columns:
        df = df.set_index('timestamp')
    if not isinstance(df.index, pd.DatetimeIndex):
        df.index = pd.to_datetime(df.index)

    print(f"Symbol={symbol} Interval=4h Days={days}")
    print(f"Bars returned: {len(df)}")
    print(f"Date range: {df.index.min()} -> {df.index.max()}")
    print(df.head())


if __name__ == "__main__":
    main()


