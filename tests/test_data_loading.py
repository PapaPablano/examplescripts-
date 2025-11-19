"""Tests for data loading validations."""

from pathlib import Path

import pandas as pd
import pytest

from option_analysis.data_loading import DataLoader


def _write_csv(path: Path, frame: pd.DataFrame) -> None:
    frame.to_csv(path, index=False)


def test_data_loader_detects_missing_columns(tmp_path):
    csv_path = tmp_path / "sample.csv"
    _write_csv(csv_path, pd.DataFrame({"a": [1], "b": [2]}))

    loader = DataLoader(
        data_dir=tmp_path,
        file_pattern="*.csv",
        expected_columns=["a", "b", "c"],
        allow_empty=False,
    )

    with pytest.raises(ValueError, match="Missing expected columns"):
        loader.load()


def test_data_loader_enforces_null_ratio(tmp_path):
    csv_path = tmp_path / "sample.csv"
    _write_csv(
        csv_path,
        pd.DataFrame({"a": [1, None, 3], "b": [1, 2, 3]}),
    )

    loader = DataLoader(
        data_dir=tmp_path,
        file_pattern="*.csv",
        expected_columns=["a", "b"],
        max_null_ratio=0.2,
    )

    with pytest.raises(ValueError, match="Null ratio exceeded"):
        loader.load()


def test_data_loader_coerces_types(tmp_path):
    csv_path = tmp_path / "sample.csv"
    _write_csv(
        csv_path,
        pd.DataFrame({"a": ["1", "2"], "b": ["2024-01-01", "2024-01-02"]}),
    )

    loader = DataLoader(
        data_dir=tmp_path,
        file_pattern="*.csv",
        expected_columns=["a", "b"],
        dtype_overrides={"a": "int64"},
        parse_dates=["b"],
    )

    frame = loader.load()

    assert frame["a"].dtype == "int64"
    assert pd.api.types.is_datetime64_any_dtype(frame["b"]) 


def test_data_loader_handles_expected_columns_generator(tmp_path):
    loader = DataLoader(
        data_dir=tmp_path,
        file_pattern="*.csv",
        expected_columns=(col for col in ["a", "b"]),
        allow_empty=True,
    )

    frame = loader.load()

    assert list(frame.columns) == ["a", "b"]


def test_data_loader_drops_duplicates(tmp_path):
    first = tmp_path / "first.csv"
    second = tmp_path / "second.csv"
    rows = pd.DataFrame({"a": [1, 1], "b": [2, 2]})
    _write_csv(first, rows)
    _write_csv(second, rows)

    loader = DataLoader(
        data_dir=tmp_path,
        file_pattern="*.csv",
        expected_columns=["a", "b"],
        drop_duplicates_subset=["a", "b"],
    )

    frame = loader.load()

    assert len(frame) == 1
    assert frame.iloc[0]["a"] == 1
    assert frame.iloc[0]["b"] == 2


def test_data_loader_detects_missing_columns_per_file(tmp_path):
    good = tmp_path / "good.csv"
    bad = tmp_path / "bad.csv"
    _write_csv(good, pd.DataFrame({"a": [1], "b": [2]}))
    _write_csv(bad, pd.DataFrame({"a": [3]}))

    loader = DataLoader(
        data_dir=tmp_path,
        file_pattern="*.csv",
        expected_columns=["a", "b"],
    )

    with pytest.raises(ValueError) as exc_info:
        loader.load()

    assert "bad.csv" in str(exc_info.value)


def test_data_loader_allow_empty_returns_schema(tmp_path):
    loader = DataLoader(
        data_dir=tmp_path,
        file_pattern="*.csv",
        expected_columns=["a", "b", "c"],
        allow_empty=True,
    )

    frame = loader.load()

    assert list(frame.columns) == ["a", "b", "c"]
    assert frame.empty
