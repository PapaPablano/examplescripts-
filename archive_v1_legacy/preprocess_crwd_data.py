"""Utility script to prepare CRWD price data for ARIMA-GARCH experiments.

Generates cleaned datasets that reduce intraday gaps and aggregate to
business-day granularity. Designed to be run from the project root.
"""

from __future__ import annotations

import argparse
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Tuple

import numpy as np
import pandas as pd
from pandas import DatetimeTZDtype
from pandas.tseries.offsets import CustomBusinessHour

LOGGER = logging.getLogger(__name__)

TRADING_START = "09:30"
TRADING_END = "16:00"
EXPECTED_BARS_PER_DAY = 7  # 9:30 -> 15:30 in 60 minute steps


@dataclass(slots=True)
class DatasetArtifacts:
    name: str
    frame: pd.DataFrame
    path: Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prepare CRWD datasets for forecasting experiments.")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("src/option_analysis/samplefiles/NASDAQ_CRWD, 60_34484.csv"),
        help="Path to the raw CRWD CSV file (default mirrors repository layout).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("."),
        help="Directory where processed CSV files will be written.",
    )
    parser.add_argument(
        "--timezone",
        default="America/New_York",
        help="Timezone to interpret timestamps (default: America/New_York).",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow overwriting existing output files.",
    )
    return parser.parse_args()


def load_price_frame(path: Path, timezone: str) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Input CSV not found: {path}")

    frame = pd.read_csv(path)
    if frame.empty:
        raise ValueError("Input CSV is empty")

    if "timestamp" in frame.columns:
        timestamp = pd.to_datetime(frame["timestamp"], utc=True)
    elif "time" in frame.columns:
        timestamp = pd.to_datetime(frame["time"], unit="s", utc=True)
    else:
        raise ValueError("CSV must include either 'timestamp' or epoch 'time' column")

    frame = frame.rename(
        columns={
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
        }
    )
    for required in ("open", "high", "low", "close"):
        if required not in frame.columns:
            raise ValueError(f"Required price column missing: {required}")

    numeric_cols = [col for col in ["open", "high", "low", "close", "volume"] if col in frame.columns]
    frame[numeric_cols] = frame[numeric_cols].apply(pd.to_numeric, errors="coerce")

    local_ts = timestamp.dt.tz_convert(timezone)
    frame.index = local_ts
    frame = frame.sort_index()
    frame = frame[~frame.index.duplicated(keep="first")]
    return frame


def reindex_trading_session(session: pd.DataFrame) -> pd.DataFrame:
    if session.empty:
        return session
    start = session.index[0].normalize() + pd.to_timedelta(f"{TRADING_START}:00")
    expected = pd.date_range(start=start, periods=EXPECTED_BARS_PER_DAY, freq="60min", tz=session.index.tz)
    aligned = session.reindex(expected)
    return aligned.interpolate(method="time").ffill().bfill()


def build_trading_hours_dataset(frame: pd.DataFrame) -> pd.DataFrame:
    trading = frame.between_time(TRADING_START, TRADING_END, inclusive="left").copy()
    if trading.empty:
        raise ValueError("Trading-hours filter produced no rows; check input data")

    aligned_sessions = [reindex_trading_session(group) for _, group in trading.groupby(trading.index.date)]
    aligned = pd.concat(aligned_sessions).sort_index()
    aligned["session_date"] = aligned.index.normalize()
    aligned["bar_number"] = aligned.groupby("session_date").cumcount() + 1
    aligned["elapsed_hours"] = np.arange(len(aligned), dtype=float)
    return aligned


def build_daily_dataset(frame: pd.DataFrame) -> pd.DataFrame:
    daily = frame.resample("B").agg(
        {
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last",
            "volume": "sum",
        }
    )
    daily = daily.dropna(subset=["open", "high", "low", "close"])
    return daily


def build_business_day_intraday_dataset(frame: pd.DataFrame) -> pd.DataFrame:
    filtered = frame[frame.index.dayofweek < 5].copy()
    if filtered.empty:
        raise ValueError("Business-day filter produced no rows")

    bh_offset = CustomBusinessHour(start=TRADING_START, end="17:00")
    normalized_index = pd.date_range(start=filtered.index[0], periods=len(filtered), freq=bh_offset)
    filtered["normalized_timestamp"] = normalized_index
    return filtered


def finalize_frame(frame: pd.DataFrame, timezone: str) -> pd.DataFrame:
    frame = frame.copy()
    frame.reset_index(names="timestamp", inplace=True)
    frame["timestamp"] = frame["timestamp"].dt.tz_convert(timezone).dt.tz_localize(None)
    for column in frame.columns:
        if column == "timestamp":
            continue
        dtype = frame[column].dtype
        if isinstance(dtype, DatetimeTZDtype):
            frame[column] = frame[column].dt.tz_convert(timezone).dt.tz_localize(None)
    return frame


def finalize_business_frame(frame: pd.DataFrame, timezone: str) -> pd.DataFrame:
    frame = frame.copy()
    frame.reset_index(names="timestamp", inplace=True)
    frame["timestamp"] = frame["timestamp"].dt.tz_convert(timezone).dt.tz_localize(None)
    for column in frame.columns:
        if column == "timestamp":
            continue
        dtype = frame[column].dtype
        if isinstance(dtype, DatetimeTZDtype):
            frame[column] = frame[column].dt.tz_convert(timezone).dt.tz_localize(None)
    return frame


def write_artifacts(artifacts: Iterable[DatasetArtifacts], overwrite: bool) -> None:
    for artifact in artifacts:
        if artifact.path.exists() and not overwrite:
            raise FileExistsError(f"Refusing to overwrite existing file: {artifact.path}")
        artifact.frame.to_csv(artifact.path, index=False)
        LOGGER.info("Wrote %s to %s (%d rows)", artifact.name, artifact.path, len(artifact.frame))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()

    raw = load_price_frame(args.input, args.timezone)

    trading = build_trading_hours_dataset(raw)
    daily = build_daily_dataset(raw)
    business = build_business_day_intraday_dataset(raw)

    trading_out = finalize_business_frame(trading, args.timezone)
    daily_out = finalize_frame(daily, args.timezone)
    business_out = finalize_business_frame(business, args.timezone)

    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    artifacts = [
        DatasetArtifacts("trading-hours", trading_out, output_dir / "CRWD_trading_hours.csv"),
        DatasetArtifacts("daily", daily_out, output_dir / "CRWD_daily.csv"),
        DatasetArtifacts("business-day", business_out, output_dir / "CRWD_business_days.csv"),
    ]
    write_artifacts(artifacts, overwrite=args.overwrite)


if __name__ == "__main__":
    main()
