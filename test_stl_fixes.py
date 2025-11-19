"""
Test STL decomposition with defensive checks
"""

import pandas as pd
import numpy as np
from kaggle_inspired_dashboard.data.stl_decomposition import (
    add_stl_features,
    stl_decompose,
)
import logging

logging.basicConfig(level=logging.DEBUG)

print("=" * 70)
print("TEST 1: Insufficient data (less than 2 × seasonal)")
print("=" * 70)

# Create small dataset (only 20 points, need 26 for seasonal=13)
dates = pd.date_range("2024-01-01", periods=20, freq="D")
df_small = pd.DataFrame({"close": np.random.randn(20).cumsum() + 100}, index=dates)

print(f"\nData length: {len(df_small)}")
print(f"Required: 26 (2 × seasonal=13)")

result_small = add_stl_features(df_small, column="close", seasonal=13)
print(f"\nResult columns: {result_small.columns.tolist()}")
print(
    f"STL trend (should be NaN): {result_small['close_stl_trend'].dropna().shape[0]} non-null values"
)

print("\n" + "=" * 70)
print("TEST 2: Valid data (sufficient length)")
print("=" * 70)

# Create larger dataset (100 points, sufficient for seasonal=13)
dates = pd.date_range("2024-01-01", periods=100, freq="D")
df_large = pd.DataFrame(
    {"close": np.sin(np.arange(100) * 0.2) * 10 + np.random.randn(100) * 2 + 100},
    index=dates,
)

print(f"\nData length: {len(df_large)}")
print(f"Required: 26 (2 × seasonal=13)")

result_large = add_stl_features(df_large, column="close", seasonal=13)
print(f"\nResult columns: {result_large.columns.tolist()}")
print(
    f"STL trend (should have values): {result_large['close_stl_trend'].dropna().shape[0]} non-null values"
)
print(
    f"STL seasonal: {result_large['close_stl_seasonal'].dropna().shape[0]} non-null values"
)
print(
    f"STL residual: {result_large['close_stl_residual'].dropna().shape[0]} non-null values"
)

print("\n" + "=" * 70)
print("TEST 3: Non-DatetimeIndex")
print("=" * 70)

# Create DataFrame with integer index
df_int_index = pd.DataFrame({"close": np.random.randn(100).cumsum() + 100})

print(f"\nIndex type: {type(df_int_index.index).__name__}")

result_int = add_stl_features(df_int_index, column="close", seasonal=13)
print(
    f"STL trend (should be NaN): {result_int['close_stl_trend'].dropna().shape[0]} non-null values"
)

print("\n" + "=" * 70)
print("TEST 4: Constant series (would crash STL)")
print("=" * 70)

dates = pd.date_range("2024-01-01", periods=100, freq="D")
df_constant = pd.DataFrame({"close": [100.0] * 100}, index=dates)

print(f"\nData: All values = 100.0")
print(f"Std: {df_constant['close'].std()}")

series_constant = df_constant["close"]
trend, seasonal, residual = stl_decompose(series_constant, seasonal=13)

print(f"Trend: {trend.dropna().shape[0]} non-null values")
print(f"Seasonal: {seasonal.dropna().shape[0]} non-null values")
print(f"Residual: {residual.dropna().shape[0]} non-null values")

print("\n" + "=" * 70)
print("TEST 5: Data with NaN values")
print("=" * 70)

dates = pd.date_range("2024-01-01", periods=100, freq="D")
data_with_nan = np.sin(np.arange(100) * 0.2) * 10 + np.random.randn(100) * 2 + 100
data_with_nan[20:30] = np.nan  # Insert NaN values

df_nan = pd.DataFrame({"close": data_with_nan}, index=dates)

print(f"\nTotal points: {len(df_nan)}")
print(f"Non-null points: {df_nan['close'].dropna().shape[0]}")
print(f"NaN points: {df_nan['close'].isna().sum()}")

result_nan = add_stl_features(df_nan, column="close", seasonal=13)
print(f"\nSTL trend: {result_nan['close_stl_trend'].dropna().shape[0]} non-null values")

print("\n" + "=" * 70)
print("✅ ALL DEFENSIVE CHECKS TESTED")
print("=" * 70)
