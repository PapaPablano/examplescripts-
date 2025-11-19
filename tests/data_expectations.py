#!/usr/bin/env python3
"""
Data quality validation for OHLCV data.
Ensures data integrity before feature engineering and modeling.

Usage:
    python tests/data_expectations.py

Or programmatically:
    from tests.data_expectations import validate_ohlcv_data
    is_valid, results = validate_ohlcv_data(df)
"""

import pandas as pd
import numpy as np
from typing import Tuple, Dict, Any, List
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))


def validate_ohlcv_data(df: pd.DataFrame) -> Tuple[bool, Dict[str, Any]]:
    """
    Validate OHLCV DataFrame for data quality.

    Args:
        df: DataFrame with OHLCV data

    Returns:
        Tuple of (is_valid, validation_results)
    """
    errors = []
    warnings = []
    checks_passed = 0
    checks_failed = 0

    # Required columns check
    required_cols = ["timestamp", "open", "high", "low", "close", "volume"]
    missing_cols = set(required_cols) - set(df.columns)
    if missing_cols:
        errors.append(f"Missing required columns: {missing_cols}")
        checks_failed += 1
        return False, {
            "success": False,
            "errors": errors,
            "warnings": warnings,
            "checks_passed": checks_passed,
            "checks_failed": checks_failed,
            "total_checks": checks_passed + checks_failed,
            "data_points": len(df),
        }
    else:
        checks_passed += 1

    # Check for null values
    null_counts = df[required_cols].isnull().sum()
    if null_counts.any():
        null_info = null_counts[null_counts > 0].to_dict()
        errors.append(f"Null values found: {null_info}")
        checks_failed += 1
    else:
        checks_passed += 1

    # Check for positive prices
    price_cols = ["open", "high", "low", "close"]
    for col in price_cols:
        if (df[col] <= 0).any():
            count = (df[col] <= 0).sum()
            errors.append(f"{col} contains {count} non-positive values")
            checks_failed += 1
        else:
            checks_passed += 1

    # Check for non-negative volume
    if (df["volume"] < 0).any():
        count = (df["volume"] < 0).sum()
        errors.append(f"Volume contains {count} negative values")
        checks_failed += 1
    else:
        checks_passed += 1

    # Check high >= low
    if (df["high"] < df["low"]).any():
        count = (df["high"] < df["low"]).sum()
        errors.append(f"High < Low in {count} rows")
        checks_failed += 1
    else:
        checks_passed += 1

    # Check high >= max(open, close)
    max_oc = df[["open", "close"]].max(axis=1)
    if (df["high"] < max_oc).any():
        count = (df["high"] < max_oc).sum()
        errors.append(f"High < max(Open, Close) in {count} rows")
        checks_failed += 1
    else:
        checks_passed += 1

    # Check low <= min(open, close)
    min_oc = df[["open", "close"]].min(axis=1)
    if (df["low"] > min_oc).any():
        count = (df["low"] > min_oc).sum()
        errors.append(f"Low > min(Open, Close) in {count} rows")
        checks_failed += 1
    else:
        checks_passed += 1

    # Check for duplicate timestamps
    if df["timestamp"].duplicated().any():
        dup_count = df["timestamp"].duplicated().sum()
        warnings.append(f"Found {dup_count} duplicate timestamps")

    # Check for chronological order
    if not df["timestamp"].is_monotonic_increasing:
        warnings.append("Data is not in chronological order")

    # Check for outliers (prices > 10x interquartile range)
    for col in price_cols:
        Q1 = df[col].quantile(0.25)
        Q3 = df[col].quantile(0.75)
        IQR = Q3 - Q1
        outlier_mask = (df[col] < (Q1 - 10 * IQR)) | (df[col] > (Q3 + 10 * IQR))
        outlier_count = outlier_mask.sum()
        if outlier_count > 0:
            warnings.append(f"{col} has {outlier_count} extreme outliers")

    # Check volume outliers
    volume_Q1 = df["volume"].quantile(0.25)
    volume_Q3 = df["volume"].quantile(0.75)
    volume_IQR = volume_Q3 - volume_Q1
    volume_outliers = (df["volume"] > (volume_Q3 + 10 * volume_IQR)).sum()
    if volume_outliers > 0:
        warnings.append(f"Volume has {volume_outliers} extreme outliers")

    is_valid = len(errors) == 0

    return is_valid, {
        "success": is_valid,
        "errors": errors,
        "warnings": warnings,
        "checks_passed": checks_passed,
        "checks_failed": checks_failed,
        "total_checks": checks_passed + checks_failed,
        "data_points": len(df),
    }


def validate_dataframe_with_custom_checks(df: pd.DataFrame) -> Tuple[bool, List[str]]:
    """
    Additional custom validation checks (simplified version).

    Args:
        df: DataFrame with OHLCV data

    Returns:
        Tuple of (is_valid, list of error messages)
    """
    errors = []

    # Check high >= low
    if (df["high"] < df["low"]).any():
        errors.append("High is less than Low in some rows")

    # Check high >= max(open, close)
    max_oc = df[["open", "close"]].max(axis=1)
    if (df["high"] < max_oc).any():
        invalid_count = (df["high"] < max_oc).sum()
        errors.append(f"High < max(Open, Close) in {invalid_count} rows")

    # Check low <= min(open, close)
    min_oc = df[["open", "close"]].min(axis=1)
    if (df["low"] > min_oc).any():
        invalid_count = (df["low"] > min_oc).sum()
        errors.append(f"Low > min(Open, Close) in {invalid_count} rows")

    # Check for duplicate timestamps
    if df["timestamp"].duplicated().any():
        dup_count = df["timestamp"].duplicated().sum()
        errors.append(f"Found {dup_count} duplicate timestamps")

    # Check for chronological order
    if not df["timestamp"].is_monotonic_increasing:
        errors.append("Data is not in chronological order")

    return len(errors) == 0, errors


def print_validation_results(results: Dict[str, Any]) -> None:
    """Pretty print validation results."""
    print(f"\n{'='*60}")
    print(f"  Validation Result: {'✓ PASSED' if results['success'] else '✗ FAILED'}")
    print(f"{'='*60}")
    print(f"  Data points: {results['data_points']}")
    print(f"  Checks passed: {results['checks_passed']}/{results['total_checks']}")
    print(f"  Checks failed: {results['checks_failed']}/{results['total_checks']}")

    if results["errors"]:
        print(f"\n  Errors:")
        for error in results["errors"]:
            print(f"    ✗ {error}")

    if results["warnings"]:
        print(f"\n  Warnings:")
        for warning in results["warnings"]:
            print(f"    ⚠ {warning}")

    print(f"{'='*60}\n")


def main():
    """Demo validation with sample data."""
    print("=== OHLCV Data Validation Demo ===\n")

    # Create sample valid data
    dates = pd.date_range(start="2024-01-01", periods=100, freq="D")
    base_price = 100

    np.random.seed(42)

    df_valid = pd.DataFrame(
        {
            "timestamp": dates,
            "open": base_price + np.random.randn(100) * 2,
            "high": base_price + np.random.randn(100) * 2 + 2,
            "low": base_price + np.random.randn(100) * 2 - 2,
            "close": base_price + np.random.randn(100) * 2,
            "volume": np.random.randint(1000000, 10000000, 100),
        }
    )

    # Ensure high/low constraints
    df_valid["high"] = df_valid[["open", "high", "close"]].max(axis=1)
    df_valid["low"] = df_valid[["open", "low", "close"]].min(axis=1)

    print("Test 1: Validating VALID data...")
    is_valid, results = validate_ohlcv_data(df_valid)
    print_validation_results(results)

    # Test 2: Invalid data (high < low)
    print("\nTest 2: Validating INVALID data (high < low)...")
    df_invalid = df_valid.copy()
    df_invalid.loc[0, "high"] = float(df_invalid.loc[0, "low"]) - 1.0

    is_valid, results = validate_ohlcv_data(df_invalid)
    print_validation_results(results)

    # Test 3: Missing columns
    print("\nTest 3: Validating data with MISSING columns...")
    df_missing = df_valid[["timestamp", "open", "close"]].copy()

    is_valid, results = validate_ohlcv_data(df_missing)
    print_validation_results(results)

    # Test 4: Null values
    print("\nTest 4: Validating data with NULL values...")
    df_nulls = df_valid.copy()
    df_nulls.loc[5:10, "close"] = np.nan

    is_valid, results = validate_ohlcv_data(df_nulls)
    print_validation_results(results)

    print("=== Validation Demo Complete ===")
    print("\nUsage in your code:")
    print("  from tests.data_expectations import validate_ohlcv_data")
    print("  is_valid, results = validate_ohlcv_data(df)")
    print("  if not is_valid:")
    print("      print(f'Validation failed: {results[\"errors\"]}')")


if __name__ == "__main__":
    main()
