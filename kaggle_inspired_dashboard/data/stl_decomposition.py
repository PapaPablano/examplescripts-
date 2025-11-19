"""
STL Decomposition Features
Blueprint Section 2.1.F

Approach: Use STL (Seasonal and Trend decomposition using LOESS)
Components: Trend, Seasonal, Residual

from statsmodels.tsa.seasonal import STL
decomposition = STL(series, seasonal=13).fit()
trend = decomposition.trend
seasonal = decomposition.seasonal
residual = decomposition.resid
"""

from statsmodels.tsa.seasonal import STL
import pandas as pd
import numpy as np
from typing import Tuple, Dict
import logging

logger = logging.getLogger(__name__)


def stl_decompose(
    series: pd.Series, seasonal: int = 13, trend: int = None
) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """
    Perform STL decomposition

    Args:
        series: Time series to decompose
        seasonal: Length of seasonal cycle (13 = ~quarterly for daily data)
        trend: Length of trend smoother (None = auto)

    Returns:
        (trend, seasonal, residual) components
    """

    # Remove NaN values for STL
    series_clean = series.dropna()

    # Defensive check: minimum required length
    min_required = seasonal * 2
    if len(series_clean) < min_required:
        logger.warning(
            f"Insufficient data for STL decomposition: "
            f"{len(series_clean)} points < {min_required} required (2 × seasonal={seasonal})"
        )
        # Return series as trend, zeros for seasonal/residual
        return (
            series,
            pd.Series(0, index=series.index),
            pd.Series(0, index=series.index),
        )

    # Check for constant series (would cause STL to fail)
    if series_clean.std() == 0 or series_clean.nunique() == 1:
        logger.warning(f"Series is constant (std=0), cannot perform STL decomposition")
        return (
            series,
            pd.Series(0, index=series.index),
            pd.Series(0, index=series.index),
        )

    # Force frequency for STL (fixes "Unable to determine period" error)
    # Market data has gaps (weekends/holidays), so we need to create a continuous index
    if isinstance(series_clean.index, pd.DatetimeIndex):
        if series_clean.index.freq is None:
            try:
                # Remove timezone if present (STL doesn't handle tz-aware indices well)
                if series_clean.index.tz is not None:
                    series_clean.index = series_clean.index.tz_localize(None)

                # Create continuous daily index
                date_range = pd.date_range(
                    start=series_clean.index.min(),
                    end=series_clean.index.max(),
                    freq="D",
                )
                # Reindex with continuous dates and forward-fill gaps
                series_clean = series_clean.reindex(date_range, method="ffill")
                logger.debug(
                    f"Reindexed to continuous daily frequency with {len(series_clean)} points"
                )
            except Exception as e:
                logger.debug(f"Could not set frequency: {e}")

    try:
        # Perform STL decomposition
        stl = STL(series_clean, seasonal=seasonal, trend=trend)
        result = stl.fit()
    except Exception as e:
        logger.error(f"STL decomposition failed: {e}")
        logger.debug(
            f"Series info: length={len(series_clean)}, "
            f"range=[{series_clean.min():.2f}, {series_clean.max():.2f}], "
            f"std={series_clean.std():.2f}"
        )
        # Return fallback values
        return (
            series,
            pd.Series(0, index=series.index),
            pd.Series(0, index=series.index),
        )

    # Align with original index
    # If we reindexed to continuous dates, map back to original dates only
    trend_series = pd.Series(result.trend, index=series_clean.index)
    seasonal_series = pd.Series(result.seasonal, index=series_clean.index)
    residual_series = pd.Series(result.resid, index=series_clean.index)

    # Reindex to match original series (will have NaN for dates we filled)
    trend_full = trend_series.reindex(series.index)
    seasonal_full = seasonal_series.reindex(series.index)
    residual_full = residual_series.reindex(series.index)

    return trend_full, seasonal_full, residual_full


def add_stl_features(
    df: pd.DataFrame, column: str = "close", seasonal: int = 13
) -> pd.DataFrame:
    """
    Add STL decomposition features to DataFrame

    Args:
        df: DataFrame with time series data
        column: Column to decompose
        seasonal: Seasonal period (13 for quarterly)

    Returns:
        DataFrame with added STL features
    """

    df = df.copy()

    if column not in df.columns:
        logger.warning(f"Column '{column}' not found")
        return df

    # Defensive checks
    series = df[column].dropna()

    # Check 1: Minimum data length (STL needs at least 2 * seasonal points)
    min_required = seasonal * 2
    if len(series) < min_required:
        logger.warning(
            f"Insufficient data for STL: {len(series)} points < {min_required} required. "
            f"Skipping STL decomposition."
        )
        for suffix in [
            "_stl_trend",
            "_stl_seasonal",
            "_stl_residual",
            "_trend_strength",
            "_seasonal_strength",
            "_detrended",
            "_deseasonalized",
            "_residual_abs",
            "_residual_squared",
        ]:
            df[f"{column}{suffix}"] = np.nan
        return df

    # Check 2: Valid DatetimeIndex
    if not isinstance(df.index, pd.DatetimeIndex):
        logger.warning(
            f"DataFrame index is not DatetimeIndex (type: {type(df.index).__name__}). "
            f"STL decomposition requires proper datetime index."
        )
        for suffix in [
            "_stl_trend",
            "_stl_seasonal",
            "_stl_residual",
            "_trend_strength",
            "_seasonal_strength",
            "_detrended",
            "_deseasonalized",
            "_residual_abs",
            "_residual_squared",
        ]:
            df[f"{column}{suffix}"] = np.nan
        return df

    # Check 3: Index sorted and unique
    if not df.index.is_monotonic_increasing:
        logger.warning("DataFrame index is not sorted. Sorting by index.")
        df = df.sort_index()

    if df.index.has_duplicates:
        logger.warning("DataFrame index has duplicates. Removing duplicates.")
        df = df[~df.index.duplicated(keep="first")]

    # Check 4: Log data summary for debugging
    logger.info(f"Performing STL decomposition on '{column}'")
    logger.debug(f"Data range: {df.index[0]} to {df.index[-1]}")
    logger.debug(f"Total points: {len(df)}, Non-null points: {len(series)}")
    logger.debug(f"Value range: [{series.min():.2f}, {series.max():.2f}]")

    # Decompose
    trend, seasonal_comp, residual = stl_decompose(df[column], seasonal=seasonal)

    # Add components
    df[f"{column}_stl_trend"] = trend
    df[f"{column}_stl_seasonal"] = seasonal_comp
    df[f"{column}_stl_residual"] = residual

    # Derived features
    # 1. Trend strength (how much of variation is explained by trend)
    df[f"{column}_trend_strength"] = (
        df[f"{column}_stl_trend"].rolling(20).std() / df[column].rolling(20).std()
    )

    # 2. Seasonal strength
    df[f"{column}_seasonal_strength"] = (
        df[f"{column}_stl_seasonal"].abs() / df[column].abs()
    )

    # 3. Detrended price (price - trend)
    df[f"{column}_detrended"] = df[column] - df[f"{column}_stl_trend"]

    # 4. Deseasonalized price (price - seasonal)
    df[f"{column}_deseasonalized"] = df[column] - df[f"{column}_stl_seasonal"]

    # 5. Residual analysis
    df[f"{column}_residual_abs"] = df[f"{column}_stl_residual"].abs()
    df[f"{column}_residual_squared"] = df[f"{column}_stl_residual"] ** 2

    logger.info("✓ STL decomposition complete")

    return df


def analyze_stl_components(df: pd.DataFrame, column: str = "close") -> Dict:
    """
    Analyze STL components and return statistics

    Returns:
        Dict with component statistics
    """

    trend_col = f"{column}_stl_trend"
    seasonal_col = f"{column}_stl_seasonal"
    residual_col = f"{column}_stl_residual"

    if trend_col not in df.columns:
        return {}

    stats = {
        "trend_direction": (
            "increasing"
            if df[trend_col].iloc[-1] > df[trend_col].iloc[0]
            else "decreasing"
        ),
        "trend_change": float(df[trend_col].iloc[-1] - df[trend_col].iloc[0]),
        "seasonal_amplitude": float(df[seasonal_col].abs().mean()),
        "seasonal_max": float(df[seasonal_col].max()),
        "seasonal_min": float(df[seasonal_col].min()),
        "residual_std": float(df[residual_col].std()),
        "residual_mean_abs": float(df[residual_col].abs().mean()),
    }

    # Variance decomposition
    total_var = float(df[column].var())
    trend_var = float(df[trend_col].var())
    seasonal_var = float(df[seasonal_col].var())
    residual_var = float(df[residual_col].var())

    if total_var > 0:
        stats["variance_trend_pct"] = (trend_var / total_var) * 100
        stats["variance_seasonal_pct"] = (seasonal_var / total_var) * 100
        stats["variance_residual_pct"] = (residual_var / total_var) * 100
    else:
        stats["variance_trend_pct"] = 0.0
        stats["variance_seasonal_pct"] = 0.0
        stats["variance_residual_pct"] = 0.0

    return stats
