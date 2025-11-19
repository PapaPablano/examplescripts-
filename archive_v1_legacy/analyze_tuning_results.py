"""Visualise and summarise XGBoost hyperparameter experiments."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def main() -> None:
    try:
    import matplotlib.pyplot as plt  # type: ignore
    import seaborn as sns  # type: ignore
    except ImportError as exc:  # pragma: no cover - plotting dependencies optional
        raise RuntimeError(
            "matplotlib and seaborn are required for analysis. Install them via 'pip install matplotlib seaborn'."
        ) from exc

    sns.set_theme(style="whitegrid")

    experiments_path = Path("xgboost_experiments.csv")
    if not experiments_path.exists():
        raise FileNotFoundError(
            "Experiment log not found. Run xgboost_tuning.py to generate xgboost_experiments.csv first."
        )

    experiments = pd.read_csv(experiments_path)
    if experiments.empty:
        raise ValueError("Experiment log is empty; nothing to analyse.")

    metrics = ["mae", "rmse", "mape"]
    available_metrics = [metric for metric in metrics if metric in experiments]

    if not available_metrics:
        raise ValueError("Experiment log missing metric columns; ensure tuning script logged metrics.")

    plt.figure(figsize=(14, 5))
    for idx, metric in enumerate(available_metrics, start=1):
        plt.subplot(1, len(available_metrics), idx)
        sns.lineplot(data=experiments, x="experiment_id", y=metric, marker="o")
        best_value = pd.to_numeric(experiments[metric], errors="coerce").min()
        plt.axhline(y=best_value, color="red", linestyle="--", label="Best")
        plt.title(f"{metric.upper()} over experiments")
        plt.xlabel("Experiment")
        plt.ylabel(metric.upper())
        plt.legend()

    plt.tight_layout()
    output_path = Path("tuning_progress.png")
    plt.savefig(output_path, dpi=150)
    print(f"Progress plot saved to {output_path}")

    print("\nTop 5 experiments by MAE:")
    ranked = experiments.copy()
    ranked["mae"] = pd.to_numeric(ranked["mae"], errors="coerce")
    top5 = ranked.nsmallest(5, "mae")[["experiment_id", "mae", "rmse", "mape", "hyperparameters"]]
    print(top5.to_string(index=False))


if __name__ == "__main__":
    main()
