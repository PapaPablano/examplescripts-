"""Create production configuration for the tuned XGBoost model."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import pandas as pd


def main() -> None:
    model_path = Path("xgboost_tuned_model.pkl")
    experiments_path = Path("xgboost_experiments.csv")

    if not model_path.exists():
        raise FileNotFoundError("Tuned model not found. Run xgboost_tuning.py first.")
    if not experiments_path.exists():
        raise FileNotFoundError("Experiment log not found. Run xgboost_tuning.py first.")

    experiments = pd.read_csv(experiments_path)
    if experiments.empty:
        raise ValueError("Experiment log is empty; cannot determine best parameters.")

    experiments["mae"] = pd.to_numeric(experiments["mae"], errors="coerce")
    best_idx = experiments["mae"].idxmin()
    best_row = experiments.loc[best_idx]
    best_params = json.loads(best_row["hyperparameters"])

    # Touch the model to ensure it can be deserialised in production environments.
    _ = joblib.load(model_path)

    config = {
        "model_path": str(model_path),
        "hyperparameters": best_params,
        "performance": {
            "mae": best_row.get("mae"),
            "rmse": best_row.get("rmse"),
            "mape": best_row.get("mape"),
        },
        "tuning_date": best_row.get("timestamp"),
    }

    output_path = Path("production_xgboost_config.json")
    output_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(f"Production config written to {output_path}")


if __name__ == "__main__":
    main()
