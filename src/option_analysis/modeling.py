"""Model training utilities powered by XGBoost."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, Optional

import pandas as pd

if TYPE_CHECKING:  # pragma: no cover - type checking helper
    from xgboost import XGBRegressor


@dataclass(slots=True)
class ModelTrainer:
    """Train and evaluate the XGBoost model."""

    params: Dict[str, Any]
    target_col: str
    weight_col: Optional[str] = None

    def train(self, frame: pd.DataFrame) -> "XGBRegressor":
        if self.target_col not in frame:
            msg = f"Target column '{self.target_col}' missing from frame"
            raise KeyError(msg)

        drop_columns = [self.target_col]
        if self.weight_col and self.weight_col in frame:
            drop_columns.append(self.weight_col)

        features = frame.drop(columns=drop_columns)
        target = frame[self.target_col].astype(float)

        if target.isna().any():
            msg = f"Target column '{self.target_col}' contains missing values"
            raise ValueError(msg)

        if features.empty:
            raise ValueError("No feature columns available for training")

        if features.isna().any().any():
            invalid = features.columns[features.isna().any()].tolist()
            raise ValueError(f"Feature columns contain missing values: {invalid}")

        try:
            from xgboost import XGBRegressor
        except Exception as exc:  # pragma: no cover - defensive import
            msg = (
                "Unable to import XGBoost. Ensure the package is installed and the libomp "
                "runtime is available (on macOS install via 'brew install libomp')."
            )
            raise RuntimeError(msg) from exc

        sample_weight = None
        if self.weight_col:
            if self.weight_col not in frame:
                raise KeyError(f"Weight column '{self.weight_col}' missing from frame")
            sample_weight = frame[self.weight_col].astype(float)
            if sample_weight.isna().any():
                raise ValueError(f"Weight column '{self.weight_col}' contains missing values")

        try:
            model = XGBRegressor(**self.params)
            model.fit(features, target, sample_weight=sample_weight)
        except Exception as exc:  # pragma: no cover - propagate with context
            msg = (
                "XGBoost model training failed. Check that libomp is installed and that "
                "parameters are valid."
            )
            raise RuntimeError(msg) from exc

        return model

    def load_tuned_params(self, config_path: str | Path = "production_xgboost_config.json") -> Dict[str, Any]:
        """Load tuned hyperparameters from a JSON config and update the trainer."""

        path = Path(config_path)
        if not path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")

        config = json.loads(path.read_text(encoding="utf-8"))
        params = config.get("hyperparameters")
        if not isinstance(params, dict):
            raise ValueError("Config file missing 'hyperparameters' mapping")

        self.params.update(params)
        return config
