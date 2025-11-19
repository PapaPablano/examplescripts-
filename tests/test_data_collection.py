"""Tests for the multi-timeframe data collector."""

import numpy as np
import pandas as pd

import pytest

from option_analysis.data_collection import TimeframeCollector, DEFAULT_FREQUENCIES, DEFAULT_TIMEFRAMES


def _make_price_frame(periods: int = 24 * 40, freq: str = "30min") -> pd.DataFrame:
    timestamps = pd.date_range("2024-01-01", periods=periods, freq=freq)
    prices = np.linspace(100.0, 120.0, periods)
    frame = pd.DataFrame({"timestamp": timestamps, "close": prices})
    frame.loc[0, "close"] = np.nan  # Introduce NaN to ensure it is dropped
    return frame


def test_timeframe_collector_returns_expected_structure():
    frame = _make_price_frame()
    collector = TimeframeCollector()

    result = collector.collect(frame)

    assert set(result.keys()) == set(DEFAULT_TIMEFRAMES.keys())
    for timeframe, freq_map in result.items():
        assert isinstance(freq_map, dict)
        for freq_label, df in freq_map.items():
            assert freq_label in DEFAULT_FREQUENCIES
            assert not df.empty
            assert list(df.columns) == [collector.datetime_col, collector.close_col]
            # Ensure timestamps are monotonically increasing per frequency slice
            assert df[collector.datetime_col].is_monotonic_increasing


def test_timeframe_collector_respects_duration():
    frame = _make_price_frame(periods=24 * 20, freq="1h")
    collector = TimeframeCollector()

    result = collector.collect(frame)
    latest = frame["timestamp"].max()

    ten_day_daily = result["10d"]["1d"]
    earliest = ten_day_daily[collector.datetime_col].min()
    assert earliest >= latest - pd.Timedelta(days=11)  # allow resample edge overlap


def test_timeframe_collector_handles_partial_data():
    frame = _make_price_frame(periods=24 * 5, freq="1h")
    collector = TimeframeCollector()

    result = collector.collect(frame)
    # Dataset does not cover 90 days; expect partial data rather than failure
    ninety_day_hourly = result["90d"].get("1h")
    assert ninety_day_hourly is not None
    assert not ninety_day_hourly.empty


def test_timeframe_collector_requires_columns():
    frame = pd.DataFrame({"other": [1, 2, 3]})
    collector = TimeframeCollector()

    with pytest.raises(KeyError):
        collector.collect(frame)


def test_timeframe_collector_handles_single_observation():
    frame = _make_price_frame(periods=2, freq="1D")
    collector = TimeframeCollector(timeframes={"short": pd.Timedelta(hours=1)})

    result = collector.collect(frame)

    assert set(result["short"].keys()) == {"30m", "1h"}
    for df in result["short"].values():
        # Only the latest timestamp should be present.
        assert len(df) == 1
        assert df[collector.datetime_col].iloc[0] == frame["timestamp"].max()