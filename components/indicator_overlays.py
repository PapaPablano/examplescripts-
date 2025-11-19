"""
Shim indicator overlays API compatible with tests/pages.
"""

from __future__ import annotations

import pandas as pd


def add_simple_moving_average(df: pd.DataFrame, window: int = 20) -> pd.Series:
    """Return SMA series; works with 'Close' or 'close' columns.

    Returns a Series aligned with df index/row order.
    """
    if df is None or df.empty:
        return pd.Series(dtype=float)
    if "Close" in df.columns:
        series = df["Close"]
    elif "close" in df.columns:
        series = df["close"]
    else:
        # No close column, return empty
        return pd.Series(dtype=float)
    return series.rolling(window=window, min_periods=window).mean().rename(f"sma_{window}")


__all__ = ["add_simple_moving_average"]


