"""Utility functions to construct multi-timeframe price views."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Mapping

import pandas as pd

DEFAULT_TIMEFRAMES: Mapping[str, pd.Timedelta] = {
    "10d": pd.Timedelta(days=10),
    "90d": pd.Timedelta(days=90),
    "1y": pd.Timedelta(days=365),
    "3y": pd.Timedelta(days=365 * 3),
    "5y": pd.Timedelta(days=365 * 5),
}

DEFAULT_FREQUENCIES: Mapping[str, str] = {
    "30m": "30min",
    "1h": "1h",
    "4h": "4h",
    "1d": "1d",
}


@dataclass(slots=True)
class TimeframeCollector:
    """Generate resampled price slices across multiple durations and frequencies."""

    datetime_col: str = "timestamp"
    close_col: str = "close"
    timeframes: Mapping[str, pd.Timedelta] = field(default_factory=lambda: DEFAULT_TIMEFRAMES)
    frequencies: Mapping[str, str] = field(default_factory=lambda: DEFAULT_FREQUENCIES)

    def collect(self, frame: pd.DataFrame) -> Dict[str, Dict[str, pd.DataFrame]]:
        """Return a nested mapping of timeframe -> frequency -> resampled DataFrame."""
        if frame.empty:
            raise ValueError("Input frame is empty; cannot construct timeframes")

        normalized = self._prepare_frame(frame)
        if normalized.empty:
            raise ValueError("Frame does not contain any valid timestamp/close rows")

        latest_timestamp = normalized.index.max()
        result: Dict[str, Dict[str, pd.DataFrame]] = {}
        min_interval = self._infer_min_interval(normalized.index)

        for timeframe_label, duration in self.timeframes.items():
            duration = self._to_timedelta(duration)
            window_start = latest_timestamp - duration
            window = normalized.loc[window_start:]
            if window.empty:
                # Skip empty windows to avoid returning useless frames.
                result[timeframe_label] = {}
                continue

            frequency_frames: Dict[str, pd.DataFrame] = {}
            for frequency_label, frequency in self.frequencies.items():
                freq_delta = pd.to_timedelta(frequency)
                if freq_delta > duration:
                    continue
                if min_interval is not None and freq_delta < min_interval:
                    continue
                resampled = (
                    window[self.close_col]
                    .resample(frequency, label="right", closed="right")
                    .last()
                    .dropna()
                )
                if resampled.empty:
                    continue

                resampled_df = resampled.to_frame(name=self.close_col).reset_index()
                resampled_df.rename(columns={resampled_df.columns[0]: self.datetime_col}, inplace=True)
                frequency_frames[frequency_label] = resampled_df

            result[timeframe_label] = frequency_frames

        return result

    def _prepare_frame(self, frame: pd.DataFrame) -> pd.DataFrame:
        if self.datetime_col not in frame or self.close_col not in frame:
            missing = {self.datetime_col, self.close_col} - set(frame.columns)
            raise KeyError(f"Missing required columns: {sorted(missing)}")

        coerced = frame.copy()
        coerced[self.datetime_col] = pd.to_datetime(coerced[self.datetime_col], errors="coerce")
        coerced = coerced.dropna(subset=[self.datetime_col, self.close_col])
        coerced = coerced.sort_values(self.datetime_col)
        normalized = coerced.set_index(self.datetime_col)
        normalized.index = normalized.index.tz_localize(None)
        return normalized[[self.close_col]]

    def _to_timedelta(self, value: pd.Timedelta | str) -> pd.Timedelta:
        if isinstance(value, pd.Timedelta):
            return value
        if isinstance(value, str):
            return pd.to_timedelta(value)
        msg = f"Unsupported timeframe definition: {value!r}"
        raise TypeError(msg)

    @staticmethod
    def _infer_min_interval(index: pd.Index) -> pd.Timedelta | None:
        if len(index) < 2:
            return None
        diffs = index.to_series().diff().dropna()
        if diffs.empty:
            return None
        return diffs.min()
