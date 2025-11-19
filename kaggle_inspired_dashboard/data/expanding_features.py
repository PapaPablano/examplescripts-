"""
Expanding Window Statistics
Blueprint Section 2.1.C

Purpose: Capture long-term trends vs recent patterns
Example: Compare rolling average vs expanding average
"""

import pandas as pd
import numpy as np
from typing import List


def add_expanding_features(
    df: pd.DataFrame, columns: List[str] = ["close", "volume"]
) -> pd.DataFrame:
    """
    Add expanding window statistics

    Expanding windows calculate statistics from the start of the series
    to the current position, capturing long-term trends.

    Args:
        df: DataFrame with OHLCV data
        columns: Columns to calculate expanding stats for

    Returns:
        DataFrame with added expanding features
    """

    df = df.copy()

    for col in columns:
        if col not in df.columns:
            continue

        # Expanding mean (cumulative average)
        df[f"{col}_expanding_mean"] = df[col].expanding().mean()

        # Expanding std (cumulative volatility)
        df[f"{col}_expanding_std"] = df[col].expanding().std()

        # Expanding min (all-time low)
        df[f"{col}_expanding_min"] = df[col].expanding().min()

        # Expanding max (all-time high)
        df[f"{col}_expanding_max"] = df[col].expanding().max()

        # Distance from expanding mean (trend strength)
        df[f"{col}_dist_from_expanding_mean"] = (
            df[col] - df[f"{col}_expanding_mean"]
        ) / df[f"{col}_expanding_mean"]

        # Position in expanding range (0=low, 1=high)
        expanding_range = df[f"{col}_expanding_max"] - df[f"{col}_expanding_min"]
        df[f"{col}_expanding_position"] = (
            (df[col] - df[f"{col}_expanding_min"]) / expanding_range
        ).fillna(0.5)

    # Compare rolling vs expanding (regime detection)
    if "close" in columns:
        df["rolling_vs_expanding_mean"] = (
            df["close"].rolling(20).mean() / df["close_expanding_mean"]
        )

    return df


def add_expanding_ratios(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add expanding-based ratios and indicators
    """

    df = df.copy()

    if "close" in df.columns:
        # All-time high/low indicators
        df["days_since_ath"] = (df["close"] == df["close_expanding_max"]).cumsum()

        df["days_since_atl"] = (df["close"] == df["close_expanding_min"]).cumsum()

        # Drawdown from all-time high
        df["drawdown_from_ath"] = (df["close"] - df["close_expanding_max"]) / df[
            "close_expanding_max"
        ]

        # Rally from all-time low
        df["rally_from_atl"] = (df["close"] - df["close_expanding_min"]) / df[
            "close_expanding_min"
        ]

    return df
