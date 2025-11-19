"""
Advanced Feature Engineering Pipeline
Integrates all HIGH PRIORITY additions
"""

import pandas as pd
from kaggle_inspired_dashboard.data.expanding_features import (
    add_expanding_features,
    add_expanding_ratios,
)
from kaggle_inspired_dashboard.data.time_features import (
    add_time_features,
    add_trading_calendar_features,
)
from kaggle_inspired_dashboard.data.stl_decomposition import add_stl_features
import logging

logger = logging.getLogger(__name__)


def engineer_all_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply all advanced feature engineering techniques

    Adds:
    - Expanding window statistics
    - Time-based features with cyclical encoding
    - STL decomposition components

    Args:
        df: DataFrame with OHLCV data and DatetimeIndex

    Returns:
        DataFrame with 50+ additional features
    """

    logger.info("Starting advanced feature engineering pipeline...")

    initial_cols = len(df.columns)

    # 1. Expanding window features
    logger.info("Adding expanding window features...")
    df = add_expanding_features(df, columns=["close", "volume"])
    df = add_expanding_ratios(df)

    # 2. Time-based features
    logger.info("Adding time-based features...")
    df = add_time_features(df)
    df = add_trading_calendar_features(df)

    # 3. STL decomposition
    logger.info("Adding STL decomposition...")
    df = add_stl_features(
        df, column="close", seasonal=7
    )  # Weekly pattern (more robust for sparse data)

    final_cols = len(df.columns)
    added_features = final_cols - initial_cols

    logger.info(f"✓ Advanced feature engineering complete: +{added_features} features")

    return df
