"""Tests for leakage prevention utilities."""

import numpy as np
import pandas as pd
import pytest

from option_analysis.data_leakage_prevention import (
    DataLeakagePrevention,
    LeakageReport,
)


def _make_ordered_frame(rows: int = 400) -> pd.DataFrame:
    timestamps = pd.date_range("2020-01-01", periods=rows, freq="1D")
    return pd.DataFrame(
        {
            "timestamp": timestamps,
            "close": np.linspace(100.0, 200.0, rows),
            "volume": np.linspace(1000, 2000, rows),
            "target": np.linspace(0.5, 1.5, rows),
        }
    )


def test_time_based_split_preserves_order_and_sizes():
    frame = _make_ordered_frame()
    dlp = DataLeakagePrevention(timestamp_col="timestamp", target_col="target")

    result = dlp.create_time_based_splits(frame)

    assert result.train.iloc[-1]["timestamp"] <= result.validation.iloc[0]["timestamp"]
    assert result.validation.iloc[-1]["timestamp"] <= result.test.iloc[0]["timestamp"]
    assert len(result.train) > 0 and len(result.validation) > 0 and len(result.test) > 0
    assert isinstance(result.warnings, list)


def test_forward_only_features_are_shifted():
    frame = _make_ordered_frame()
    dlp = DataLeakagePrevention(timestamp_col="timestamp", target_col="target")

    features = dlp.create_forward_only_features(frame, price_col="close", volume_col="volume")

    assert np.allclose(features["close_lag_1"].dropna(), frame["close"].shift(1).dropna())
    assert np.allclose(features["close_return_1"].dropna(), frame["close"].pct_change().dropna())
    assert (features["close_rsi_14"].dropna() <= 100).all()
    assert (features["close_rsi_14"].dropna() >= 0).all()


def test_leakage_validation_flags_suspicious_columns():
    frame = _make_ordered_frame()
    frame["close_future"] = frame["close"].shift(-1)
    dlp = DataLeakagePrevention(timestamp_col="timestamp", target_col="target")

    report: LeakageReport = dlp.validate_no_future_leakage(frame, feature_columns=frame.columns)

    assert not report.passed
    assert any("Suspicious" in issue for issue in report.issues)


def test_leakage_validation_warns_on_high_correlation():
    frame = _make_ordered_frame()
    frame["perfect_corr_feature"] = frame["target"]
    dlp = DataLeakagePrevention(timestamp_col="timestamp", target_col="target")

    report = dlp.validate_no_future_leakage(frame, feature_columns=["perfect_corr_feature"])

    assert report.passed
    assert any("High absolute correlation" in warning for warning in report.warnings)
