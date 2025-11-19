"""
Time-Based Features with Cyclical Encoding
Blueprint Section 2.1.D

Components:
- Day of week (seasonality patterns)
- Month/Quarter/Year (seasonal patterns)
- Week of year (52-week cycle)
- Cyclical encoding (sine/cosine for periodicity)
"""

import pandas as pd
import numpy as np


def add_time_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add comprehensive time-based features

    Args:
        df: DataFrame with DatetimeIndex

    Returns:
        DataFrame with time features
    """

    df = df.copy()

    # Basic time components
    df["day_of_week"] = df.index.dayofweek  # 0=Monday, 6=Sunday
    df["day_of_month"] = df.index.day
    df["day_of_year"] = df.index.dayofyear
    df["week_of_year"] = df.index.isocalendar().week
    df["month"] = df.index.month
    df["quarter"] = df.index.quarter
    df["year"] = df.index.year

    # Binary indicators
    df["is_month_start"] = df.index.is_month_start.astype(int)
    df["is_month_end"] = df.index.is_month_end.astype(int)
    df["is_quarter_start"] = df.index.is_quarter_start.astype(int)
    df["is_quarter_end"] = df.index.is_quarter_end.astype(int)
    df["is_year_start"] = df.index.is_year_start.astype(int)
    df["is_year_end"] = df.index.is_year_end.astype(int)

    # Trading day indicators
    df["is_monday"] = (df["day_of_week"] == 0).astype(int)
    df["is_friday"] = (df["day_of_week"] == 4).astype(int)

    # Cyclical encoding (critical for periodicity)
    # Day of week (7-day cycle)
    df["day_of_week_sin"] = np.sin(2 * np.pi * df["day_of_week"] / 7)
    df["day_of_week_cos"] = np.cos(2 * np.pi * df["day_of_week"] / 7)

    # Day of month (30-day cycle)
    df["day_of_month_sin"] = np.sin(2 * np.pi * df["day_of_month"] / 30)
    df["day_of_month_cos"] = np.cos(2 * np.pi * df["day_of_month"] / 30)

    # Month (12-month cycle)
    df["month_sin"] = np.sin(2 * np.pi * df["month"] / 12)
    df["month_cos"] = np.cos(2 * np.pi * df["month"] / 12)

    # Week of year (52-week cycle)
    df["week_of_year_sin"] = np.sin(2 * np.pi * df["week_of_year"] / 52)
    df["week_of_year_cos"] = np.cos(2 * np.pi * df["week_of_year"] / 52)

    # Quarter (4-quarter cycle)
    df["quarter_sin"] = np.sin(2 * np.pi * df["quarter"] / 4)
    df["quarter_cos"] = np.cos(2 * np.pi * df["quarter"] / 4)

    return df


def add_trading_calendar_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add trading calendar specific features
    """

    df = df.copy()

    # Days to next month/quarter/year end
    df["days_to_month_end"] = df.index.to_series().apply(
        lambda x: (x + pd.offsets.MonthEnd(0) - x).days
    )

    df["days_to_quarter_end"] = df.index.to_series().apply(
        lambda x: (x + pd.offsets.QuarterEnd(0) - x).days
    )

    df["days_to_year_end"] = df.index.to_series().apply(
        lambda x: (x + pd.offsets.YearEnd(0) - x).days
    )

    # Week position in month (1-5)
    df["week_in_month"] = ((df["day_of_month"] - 1) // 7) + 1

    return df
