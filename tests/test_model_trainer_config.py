"""Tests for ModelTrainer utility helpers."""

from __future__ import annotations

import json
from pathlib import Path

from option_analysis.modeling import ModelTrainer


def test_load_tuned_params(tmp_path: Path) -> None:
    config_path = tmp_path / "config.json"
    config = {
        "hyperparameters": {"n_estimators": 200, "learning_rate": 0.05},
        "performance": {"mae": 10.0},
    }
    config_path.write_text(json.dumps(config), encoding="utf-8")

    trainer = ModelTrainer(params={"n_estimators": 100}, target_col="target")
    loaded = trainer.load_tuned_params(config_path)

    assert trainer.params["n_estimators"] == 200
    assert trainer.params["learning_rate"] == 0.05
    assert loaded["performance"]["mae"] == 10.0
