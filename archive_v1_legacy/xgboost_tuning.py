"""Hyperparameter tuning workflow for the XGBoost regressor.

This script performs a two-stage grid search using TimeSeriesSplit to avoid
look-ahead bias, logs every stage via the ExperimentTracker, and trains a final
model on an 80/20 chronological split. A tuned model artefact is persisted to
``xgboost_tuned_model.pkl`` for downstream deployment steps.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List, Sequence

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import make_scorer, mean_absolute_error, mean_squared_error
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit

from experiment_tracker import ExperimentTracker


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Tune XGBoost using TimeSeriesSplit.")
    parser.add_argument(
        "data",
        type=Path,
        help="Path to a CSV or Parquet file containing engineered features.",
    )
    parser.add_argument(
        "--target-col",
        default="target",
        help="Name of the target column (default: target).",
    )
    parser.add_argument(
        "--timestamp-col",
        default="timestamp",
        help="Name of the timestamp column used for chronological sorting (default: timestamp).",
    )
    parser.add_argument(
        "--tracker",
        type=Path,
        default=Path("xgboost_experiments.csv"),
        help="Path for the experiment tracker CSV (default: xgboost_experiments.csv).",
    )
    parser.add_argument(
        "--n-splits",
        type=int,
        default=5,
        help="Number of TimeSeriesSplit folds (default: 5).",
    )
    parser.add_argument(
        "--test-fraction",
        type=float,
        default=0.2,
        help="Fraction of the most recent samples reserved for hold-out evaluation (default: 0.2).",
    )
    parser.add_argument(
        "--model-output",
        type=Path,
        default=Path("xgboost_tuned_model.pkl"),
        help="Destination for the fitted model artefact (default: xgboost_tuned_model.pkl).",
    )
    return parser.parse_args()


def load_dataset(path: Path, timestamp_col: str, target_col: str) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Data file not found: {path}")

    if path.suffix.lower() in {".parquet", ".pq"}:
        frame = pd.read_parquet(path)
    else:
        frame = pd.read_csv(path)

    if timestamp_col not in frame or target_col not in frame:
        missing = {timestamp_col, target_col} - set(frame.columns)
        raise ValueError(f"Data file missing required columns: {sorted(missing)}")

    frame = frame.copy()
    frame[timestamp_col] = pd.to_datetime(frame[timestamp_col], errors="coerce")
    frame = frame.dropna(subset=[timestamp_col, target_col])
    frame = frame.sort_values(timestamp_col)
    return frame


def select_features(frame: pd.DataFrame, target_col: str, timestamp_col: str) -> List[str]:
    numeric_cols = frame.select_dtypes(include=["number"]).columns.tolist()
    candidate_features = [col for col in numeric_cols if col not in {target_col}]
    if not candidate_features:
        raise ValueError("No numeric feature columns available for tuning")
    return candidate_features


def prepare_matrices(
    frame: pd.DataFrame,
    feature_cols: Sequence[str],
    target_col: str,
) -> tuple[pd.DataFrame, pd.Series]:
    data = frame.dropna(subset=[*feature_cols, target_col])
    X = data.loc[:, feature_cols].astype(float)
    y = data[target_col].astype(float)
    if len(X) <= 10:
        raise ValueError("Dataset too small for tuning; need more than 10 samples")
    return X, y


def compute_holdout_metrics(
    y_true: pd.Series,
    y_pred: np.ndarray,
) -> dict[str, float]:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    with np.errstate(divide="ignore", invalid="ignore"):
        mape_series = np.abs((y_true - y_pred) / y_true)
    mape_series = mape_series.replace([np.inf, -np.inf], np.nan).dropna()
    mape = float(mape_series.mean() * 100.0) if not mape_series.empty else float("nan")
    return {"mae": mae, "rmse": rmse, "mape": mape}


def bounded_triplet(base: float, lower: float, upper: float) -> List[float]:
    values = {max(lower, base * 0.5), base, min(upper, base * 1.5)}
    return sorted(values)


def bounded_depth(depth: int) -> List[int]:
    values = {max(3, depth - 1), depth, min(12, depth + 1)}
    return sorted(values)


def bounded_estimators(n_estimators: int) -> List[int]:
    values = {max(50, n_estimators - 100), n_estimators, min(1000, n_estimators + 100)}
    return sorted(values)


def main() -> None:
    args = parse_args()

    tracker = ExperimentTracker(path=args.tracker)

    frame = load_dataset(args.data, args.timestamp_col, args.target_col)
    feature_cols = select_features(frame, args.target_col, args.timestamp_col)
    X, y = prepare_matrices(frame, feature_cols, args.target_col)

    if len(X) <= args.n_splits:
        raise ValueError(
            "Dataset too small for the requested number of splits; "
            "reduce --n-splits or augment the dataset."
        )

    mae_scorer = make_scorer(mean_absolute_error, greater_is_better=False)
    tscv = TimeSeriesSplit(n_splits=args.n_splits)

    print("PHASE 1: Coarse Grid Search")
    print("=" * 80)

    coarse_grid = {
        "learning_rate": [0.01, 0.05, 0.1, 0.2],
        "max_depth": [3, 5, 7, 9],
        "n_estimators": [100, 200, 300],
        "min_child_weight": [1, 3],
        "subsample": [0.8, 1.0],
        "colsample_bytree": [0.8, 1.0],
    }

    base_model = xgb.XGBRegressor(
        objective="reg:squarederror",
        random_state=42,
        n_jobs=-1,
    )

    grid_search_coarse = GridSearchCV(
        estimator=base_model,
        param_grid=coarse_grid,
        scoring=mae_scorer,
        cv=tscv,
        verbose=2,
        n_jobs=-1,
        return_train_score=False,
    )

    grid_search_coarse.fit(X, y)
    best_params_coarse = grid_search_coarse.best_params_
    best_score_coarse = -grid_search_coarse.best_score_

    tracker.log_experiment(
        params=best_params_coarse,
        metrics={"cv_score": best_score_coarse},
        notes="Coarse grid search best parameters",
    )

    print(f"Best coarse CV MAE: {best_score_coarse:.4f}")
    print(f"Best coarse params: {json.dumps(best_params_coarse, indent=2)}")

    print("\nPHASE 2: Fine-Tuning")
    print("=" * 80)

    fine_grid = {
        "learning_rate": bounded_triplet(best_params_coarse["learning_rate"], 0.01, 0.3),
        "max_depth": bounded_depth(int(best_params_coarse["max_depth"])),
        "n_estimators": bounded_estimators(int(best_params_coarse["n_estimators"])),
        "min_child_weight": [1, 3, 5],
        "gamma": [0.0, 0.1, 0.2],
        "reg_alpha": [0.0, 0.01, 0.1],
        "reg_lambda": [1.0, 1.5, 2.0],
    }

    fixed_params = {
        "subsample": best_params_coarse["subsample"],
        "colsample_bytree": best_params_coarse["colsample_bytree"],
    }

    fine_model = xgb.XGBRegressor(
        objective="reg:squarederror",
        random_state=42,
        n_jobs=-1,
        **fixed_params,
    )

    grid_search_fine = GridSearchCV(
        estimator=fine_model,
        param_grid=fine_grid,
        scoring=mae_scorer,
        cv=tscv,
        verbose=2,
        n_jobs=-1,
        return_train_score=False,
    )

    grid_search_fine.fit(X, y)
    best_params_fine = grid_search_fine.best_params_
    best_score_fine = -grid_search_fine.best_score_

    tracker.log_experiment(
        params={**best_params_fine, **fixed_params},
        metrics={"cv_score": best_score_fine},
        notes="Fine-tuning grid search best parameters",
    )

    print(f"Best fine-tuned CV MAE: {best_score_fine:.4f}")
    print(f"Best fine-tuned params: {json.dumps(best_params_fine, indent=2)}")

    print("\nPHASE 3: Final Validation")
    print("=" * 80)

    final_params = {**best_params_fine, **fixed_params}
    final_model = xgb.XGBRegressor(
        objective="reg:squarederror",
        random_state=42,
        n_jobs=-1,
        **final_params,
    )

    test_size = int(len(X) * args.test_fraction)
    if test_size < max(1, len(X) // 10):
        print("Warning: hold-out set is small; consider increasing --test-fraction.")

    split_index = len(X) - test_size
    split_index = max(args.n_splits + 1, split_index)
    X_train, X_test = X.iloc[:split_index], X.iloc[split_index:]
    y_train, y_test = y.iloc[:split_index], y.iloc[split_index:]

    final_model.fit(X_train, y_train)
    y_pred = final_model.predict(X_test)
    holdout_metrics = compute_holdout_metrics(y_test, y_pred)

    print("Hold-out metrics:")
    print(f"MAE:  {holdout_metrics['mae']:.4f}")
    print(f"RMSE: {holdout_metrics['rmse']:.4f}")
    if not np.isnan(holdout_metrics["mape"]):
        print(f"MAPE: {holdout_metrics['mape']:.2f}%")
    else:
        print("MAPE: unavailable (targets contain zeros)")

    try:
        baseline = pd.read_csv("baseline_metrics.csv").iloc[0]
        print("\nImprovement vs baseline:")
        print(
            f"MAE:  {baseline['mae']:.4f} -> {holdout_metrics['mae']:.4f}"
            f" ({(baseline['mae'] - holdout_metrics['mae']) / baseline['mae'] * 100:+.1f}%)"
        )
        print(
            f"RMSE: {baseline['rmse']:.4f} -> {holdout_metrics['rmse']:.4f}"
            f" ({(baseline['rmse'] - holdout_metrics['rmse']) / baseline['rmse'] * 100:+.1f}%)"
        )
        if not np.isnan(holdout_metrics["mape"]) and not np.isnan(baseline["mape"]):
            print(
                f"MAPE: {baseline['mape']:.4f}% -> {holdout_metrics['mape']:.4f}%"
                f" ({(baseline['mape'] - holdout_metrics['mape']) / baseline['mape'] * 100:+.1f}%)"
            )
    except FileNotFoundError:
        print("Baseline metrics not found; run xgboost_baseline.py first for comparisons.")

    tracker.log_experiment(
        params=final_params,
        metrics={
            "mae": holdout_metrics["mae"],
            "rmse": holdout_metrics["rmse"],
            "mape": holdout_metrics["mape"],
            "cv_score": best_score_fine,
        },
        notes="Final model evaluation",
    )

    args.model_output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(final_model, args.model_output)
    print(f"Tuned model saved to: {args.model_output}")

    leaderboard = tracker.summary()
    if not leaderboard.empty:
        print("\nExperiment summary:")
        print(leaderboard.to_string(index=False))

    # Persist final params for downstream scripts
    with open("best_params.json", "w", encoding="utf-8") as handle:
        json.dump({"params": final_params, "metrics": holdout_metrics}, handle, indent=2)


if __name__ == "__main__":
    main()
