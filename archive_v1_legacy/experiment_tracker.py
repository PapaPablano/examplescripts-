"""Experiment tracking utilities for XGBoost hyperparameter searches."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

import pandas as pd


@dataclass(slots=True)
class ExperimentTracker:
    """Record hyperparameter trials and associated metrics to a CSV log."""

    path: Path = field(default_factory=lambda: Path("xgboost_experiments.csv"))
    _frame: pd.DataFrame = field(init=False, default=None)

    def __post_init__(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            object.__setattr__(self, '_frame', pd.read_csv(self.path))
        else:
            object.__setattr__(self, '_frame', pd.DataFrame(
                columns=[
                    "experiment_id",
                    "timestamp",
                    "hyperparameters",
                    "mae",
                    "rmse",
                    "mape",
                    "cv_score",
                    "notes",
                ]
            ))

    def log_experiment(
        self,
        params: Dict[str, object],
        metrics: Dict[str, Optional[float]],
        *,
        notes: str = "",
    ) -> int:
        """Append a new experiment record and return the assigned experiment id."""

        experiment_id = int(len(self._frame) + 1)
        record = {
            "experiment_id": experiment_id,
            "timestamp": datetime.utcnow().isoformat(),
            "hyperparameters": json.dumps(params, sort_keys=True),
            "mae": metrics.get("mae"),
            "rmse": metrics.get("rmse"),
            "mape": metrics.get("mape"),
            "cv_score": metrics.get("cv_score"),
            "notes": notes,
        }
        new_frame = pd.concat([self._frame, pd.DataFrame([record])], ignore_index=True)
        object.__setattr__(self, '_frame', new_frame)
        self._frame.to_csv(self.path, index=False)
        return experiment_id

    def get_best_experiment(self, metric: str = "mae") -> Optional[pd.Series]:
        """Return the best experiment row for the chosen metric (smaller is better)."""

        if metric not in {"mae", "rmse", "mape", "cv_score"}:
            raise ValueError(f"Unsupported metric: {metric}")
        if self._frame.empty:
            return None

        numeric = pd.to_numeric(self._frame[metric], errors="coerce")
        if numeric.dropna().empty:
            return None
        best_idx = numeric.idxmin()
        return self._frame.loc[best_idx]

    def summary(self) -> pd.DataFrame:
        """Return a concise dataframe with key summary statistics."""

        if self._frame.empty:
            return pd.DataFrame()
        summary = {
            "total_experiments": [len(self._frame)],
            "best_mae": [pd.to_numeric(self._frame["mae"], errors="coerce").min()],
            "best_rmse": [pd.to_numeric(self._frame["rmse"], errors="coerce").min()],
            "best_mape": [pd.to_numeric(self._frame["mape"], errors="coerce").min()],
        }
        return pd.DataFrame(summary)

    @property
    def frame(self) -> pd.DataFrame:
        """Expose the underlying dataframe (read-only)."""

        return self._frame.copy()
