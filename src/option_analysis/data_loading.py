"""Data loading utilities for the option analysis platform."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping, Optional, Sequence

import pandas as pd


@dataclass(slots=True)
class DataLoader:
    """Load option market data from local files or remote sources."""

    data_dir: Path
    file_pattern: str = "*.parquet"
    expected_columns: Optional[Iterable[str]] = None
    dtype_overrides: Optional[Mapping[str, str]] = None
    parse_dates: Optional[Iterable[str]] = None
    drop_duplicates_subset: Optional[Sequence[str]] = None
    allow_empty: bool = False
    max_null_ratio: float = 0.0

    def __post_init__(self) -> None:
        if not 0.0 <= self.max_null_ratio <= 1.0:
            msg = "max_null_ratio must be between 0 and 1 inclusive"
            raise ValueError(msg)

        # Persist iterables so they can be iterated multiple times reliably.
        if self.expected_columns is not None:
            self.expected_columns = tuple(self.expected_columns)
        if self.parse_dates is not None:
            self.parse_dates = tuple(self.parse_dates)
        if self.drop_duplicates_subset is not None:
            self.drop_duplicates_subset = tuple(self.drop_duplicates_subset)

    def load(self) -> pd.DataFrame:
        """Load data frames matching the pattern and concatenate the result."""
        file_paths = sorted(self.data_dir.glob(self.file_pattern))
        if not file_paths:
            if self.allow_empty:
                columns = list(self.expected_columns) if self.expected_columns else None
                return pd.DataFrame(columns=columns)
            msg = f"No data files found in {self.data_dir} using pattern {self.file_pattern}"
            raise FileNotFoundError(msg)

        frames = [self._load_file(path) for path in file_paths]
        data = pd.concat(frames, axis=0, ignore_index=True)

        if self.drop_duplicates_subset:
            data = data.drop_duplicates(subset=list(self.drop_duplicates_subset)).reset_index(drop=True)

        self._validate_columns(data, context="combined dataset")
        data = self._coerce_dtypes(data)
        data = self._parse_dates(data)
        self._validate_nulls(data)
        return data

    def _load_file(self, path: Path) -> pd.DataFrame:
        """Load a single file based on its suffix."""
        if path.suffix == ".csv":
            frame = pd.read_csv(
                path,
                dtype=self.dtype_overrides,
                parse_dates=list(self.parse_dates) if self.parse_dates else None,
            )
        elif path.suffix == ".parquet":
            frame = pd.read_parquet(path)
        else:
            msg = f"Unsupported file type for {path}"
            raise ValueError(msg)

        frame["source_path"] = str(path)
        self._validate_columns(frame, context=str(path))
        return frame

    def _validate_columns(self, frame: pd.DataFrame, context: str = "dataset") -> None:
        """Validate presence of expected columns when provided."""
        if not self.expected_columns:
            return
        missing = set(self.expected_columns) - set(frame.columns)
        if missing:
            msg = f"Missing expected columns in {context}: {sorted(missing)}"
            raise ValueError(msg)

    def _coerce_dtypes(self, frame: pd.DataFrame) -> pd.DataFrame:
        if not self.dtype_overrides:
            return frame

        result = frame.copy()
        for column, target_dtype in self.dtype_overrides.items():
            if column not in result:
                continue
            try:
                result[column] = result[column].astype(target_dtype)
            except (TypeError, ValueError) as exc:
                msg = f"Failed to cast column '{column}' to dtype '{target_dtype}'"
                raise ValueError(msg) from exc
        return result

    def _parse_dates(self, frame: pd.DataFrame) -> pd.DataFrame:
        if not self.parse_dates:
            return frame

        result = frame.copy()
        for column in self.parse_dates:
            if column not in result:
                continue
            result[column] = pd.to_datetime(result[column], errors="coerce")
        return result

    def _validate_nulls(self, frame: pd.DataFrame) -> None:
        if not self.expected_columns:
            return

        subset = frame[list(self.expected_columns)]
        ratio = subset.isna().mean()
        violations = ratio[ratio > self.max_null_ratio]
        if not violations.empty:
            details = {col: round(val, 4) for col, val in violations.items()}
            msg = f"Null ratio exceeded for columns: {details}"
            raise ValueError(msg)
