"""Compute baseline metrics for existing XGBoost predictions."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate baseline predictions and save metrics.")
    parser.add_argument(
        "predictions",
        type=Path,
        help="Path to a CSV file containing columns 'target' and 'prediction'.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("baseline_metrics.csv"),
        help="Destination CSV for the computed baseline metrics (default: baseline_metrics.csv).",
    )
    return parser.parse_args()


def load_predictions(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Predictions file not found: {path}")

    frame = pd.read_csv(path)
    required = {"target", "prediction"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Predictions file missing required columns: {sorted(missing)}")

    frame = frame.dropna(subset=["target", "prediction"])
    if frame.empty:
        raise ValueError("Predictions file contains no valid rows after dropping missing values")
    return frame


def compute_metrics(frame: pd.DataFrame) -> dict[str, float]:
    y_true = frame["target"].astype(float)
    y_pred = frame["prediction"].astype(float)

    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))

    with np.errstate(divide="ignore", invalid="ignore"):
        mape_series = np.abs((y_true - y_pred) / y_true)
    mape_series = mape_series.replace([np.inf, -np.inf], np.nan).dropna()
    mape = float(mape_series.mean() * 100.0) if not mape_series.empty else float("nan")

    return {"mae": mae, "rmse": rmse, "mape": mape}


def compute_study_metrics(predictions: pd.DataFrame) -> dict[str, float]:
    """
    Compute metrics exactly as in the study paper:
    ME, RMSE, MAE, MPE (not MAPE).
    
    Study metrics:
    - ME (Mean Error): bias indicator, can be positive or negative
    - RMSE (Root Mean Squared Error): penalizes larger errors more heavily
    - MAE (Mean Absolute Error): average absolute deviation
    - MPE (Mean Percentage Error): average signed percentage error
    """
    actual = predictions['target'].astype(float).values
    predicted = predictions['prediction'].astype(float).values
    
    errors = actual - predicted
    
    me = float(np.mean(errors))
    rmse = float(np.sqrt(np.mean(errors ** 2)))
    mae = float(np.mean(np.abs(errors)))
    
    # MPE (Mean Percentage Error) - can be positive or negative
    with np.errstate(divide="ignore", invalid="ignore"):
        pct_errors = (errors / actual) * 100
    pct_errors = pct_errors[~np.isnan(pct_errors) & ~np.isinf(pct_errors)]
    mpe = float(np.mean(pct_errors)) if len(pct_errors) > 0 else float("nan")
    
    # MAPE for comparison (study doesn't use this)
    with np.errstate(divide="ignore", invalid="ignore"):
        abs_pct_errors = np.abs(errors / actual) * 100
    abs_pct_errors = abs_pct_errors[~np.isnan(abs_pct_errors) & ~np.isinf(abs_pct_errors)]
    mape = float(np.mean(abs_pct_errors)) if len(abs_pct_errors) > 0 else float("nan")
    
    return {
        'ME': me,
        'RMSE': rmse,
        'MAE': mae,
        'MPE': mpe,
        'MAPE (for reference)': mape
    }


def main() -> None:
    args = parse_args()
    predictions = load_predictions(args.predictions)
    metrics = compute_metrics(predictions)

    print("BASELINE METRICS (Before Tuning)")
    print("=" * 50)
    print(f"MAE:  {metrics['mae']:.2f}")
    print(f"RMSE: {metrics['rmse']:.2f}")
    if not np.isnan(metrics["mape"]):
        print(f"MAPE: {metrics['mape']:.2f}%")
    else:
        print("MAPE: unavailable (targets contain zeros)")
    print("=" * 50)

    output_path = args.output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([metrics]).to_csv(output_path, index=False)
    print(f"Baseline metrics saved to: {output_path}")


if __name__ == "__main__":
    main()
