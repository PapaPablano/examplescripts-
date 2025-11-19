"""Tests for the modeling module."""

import numpy as np
import pandas as pd
import pytest

from option_analysis.modeling import ModelTrainer


def _make_frame(include_weight: bool = False) -> pd.DataFrame:
    data = {
        "feature_1": np.linspace(0.0, 1.0, 8),
        "feature_2": np.linspace(1.0, 2.0, 8),
        "target": np.linspace(0.5, 1.5, 8),
    }
    if include_weight:
        data["weight"] = np.linspace(1.0, 2.0, 8)
    return pd.DataFrame(data)


def test_model_trainer_trains_with_weights():
    frame = _make_frame(include_weight=True)
    trainer = ModelTrainer(
        params={"n_estimators": 1, "max_depth": 1, "n_jobs": 1, "verbosity": 0},
        target_col="target",
        weight_col="weight",
    )

    try:
        model = trainer.train(frame)
    except RuntimeError as exc:
        if "libomp" in str(exc).lower():  # pragma: no cover - environment dependent
            pytest.skip("XGBoost runtime dependencies missing (libomp)")
        raise

    assert hasattr(model, "feature_names_in_")
    assert model.feature_names_in_.tolist() == ["feature_1", "feature_2"]


def test_model_trainer_trains_without_weights():
    frame = _make_frame()
    trainer = ModelTrainer(
        params={"n_estimators": 1, "max_depth": 1, "n_jobs": 1, "verbosity": 0},
        target_col="target",
    )

    try:
        model = trainer.train(frame)
    except RuntimeError as exc:
        if "libomp" in str(exc).lower():  # pragma: no cover - environment dependent
            pytest.skip("XGBoost runtime dependencies missing (libomp)")
        raise

    assert hasattr(model, "feature_names_in_")
    assert model.feature_names_in_.tolist() == ["feature_1", "feature_2"]


def test_model_trainer_requires_target_column():
    frame = _make_frame().drop(columns=["target"])
    trainer = ModelTrainer(params={}, target_col="target")

    with pytest.raises(KeyError):
        trainer.train(frame)


def test_model_trainer_rejects_missing_target():
    frame = _make_frame()
    frame.loc[0, "target"] = np.nan
    trainer = ModelTrainer(params={}, target_col="target")

    with pytest.raises(ValueError, match="contains missing values"):
        trainer.train(frame)


def test_model_trainer_rejects_missing_weights():
    frame = _make_frame(include_weight=True)
    frame.loc[0, "weight"] = np.nan
    trainer = ModelTrainer(params={}, target_col="target", weight_col="weight")

    with pytest.raises(ValueError, match="contains missing values"):
        trainer.train(frame)
