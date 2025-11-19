"""Run ARIMAGARCHOptimizer across curated configurations for CRWD data."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple

import numpy as np
import pandas as pd

from option_analysis.forecasting import (
    ARIMAGARCHConfig,
    ARIMAGARCHOptimizer,
    GridSearchResult,
    ModelDiagnostics,
    compute_log_returns,
    extend_with_acf_pacf,
    prioritized_configurations,
    suggest_orders_from_acf_pacf,
)

DEFAULT_DATA_PATH = Path("src/option_analysis/samplefiles/NASDAQ_CRWD, 60_34484.csv")
DEFAULT_OUTPUT = Path("garch_optimization_results.csv")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run ARIMAGARCH optimizer on CRWD data")
    parser.add_argument(
        "--csv-path",
        type=Path,
        default=DEFAULT_DATA_PATH,
        help="Path to the price series CSV (default: raw CRWD sample).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Path to write the ranked model comparison CSV.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow overwriting an existing output CSV.",
    )
    return parser.parse_args()


def load_price_series(path: Path) -> pd.Series:
    if not path.exists():
        raise FileNotFoundError(f"Expected data at {path}")
    frame = pd.read_csv(path)
    if "timestamp" in frame.columns:
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
    elif "time" in frame.columns:
        frame["timestamp"] = pd.to_datetime(frame["time"], unit="s", utc=True)
    else:
        raise ValueError("CSV must include 'timestamp' or epoch 'time' column")
    frame = frame.sort_values("timestamp")
    close_col = "close" if "close" in frame.columns else frame.columns[4]
    prices = frame[close_col].astype(float)
    series = pd.Series(prices.values, index=frame["timestamp"], name="close")
    series = series.dropna()
    if series.empty:
        raise ValueError("Price series is empty after cleaning")
    return series


def _unique_configs(configs: Iterable[ARIMAGARCHConfig]) -> List[ARIMAGARCHConfig]:
    seen: set[Tuple[Tuple[int, int, int], Tuple[int, ...], str, str, float | None]] = set()
    unique: List[ARIMAGARCHConfig] = []
    for cfg in configs:
        key = (cfg.arima_order, cfg.garch_order, cfg.distribution, cfg.volatility, cfg.power)
        if key in seen:
            continue
        seen.add(key)
        unique.append(cfg)
    return unique


def build_candidate_configs(d: int = 1) -> List[ARIMAGARCHConfig]:
    base = prioritized_configurations(d=d)
    manual = [
        ARIMAGARCHConfig((1, d, 1), (1, 1), distribution="normal", volatility="GARCH"),
        ARIMAGARCHConfig((1, d, 1), (1, 1), distribution="studentst", volatility="GARCH"),
        ARIMAGARCHConfig((2, d, 1), (1, 1), distribution="normal", volatility="GARCH"),
        ARIMAGARCHConfig((1, d, 2), (1, 1), distribution="studentst", volatility="GARCH"),
        ARIMAGARCHConfig((1, d, 1), (1, 0, 1), distribution="normal", volatility="EGARCH"),
        ARIMAGARCHConfig((1, d, 1), (1, 0, 1), distribution="studentst", volatility="EGARCH"),
        ARIMAGARCHConfig((1, d, 1), (1, 1, 1), distribution="normal", volatility="GARCH"),
        ARIMAGARCHConfig((1, d, 1), (1, 1, 1), distribution="studentst", volatility="GARCH"),
        ARIMAGARCHConfig((2, d, 1), (1, 0, 1), distribution="studentst", volatility="EGARCH"),
        ARIMAGARCHConfig((1, d, 1), (2, 0, 1), distribution="studentst", volatility="EGARCH"),
    ]
    return _unique_configs(base + manual)


def _extract_param(params: pd.Series, keyword: str) -> float:
    for name in params.index:
        if keyword.lower() in name.lower():
            return float(params[name])
    return float("nan")


def _collect_candidate_rows(results: Sequence[GridSearchResult]) -> List[dict]:
    rows: List[dict] = []
    for entry in results:
        forecaster = entry.forecaster
        result = forecaster.result
        params = result.garch_result.params
        diagnostics: ModelDiagnostics = entry.diagnostics
        rows.append(
            {
                "arima_order": entry.config.arima_order,
                "garch_order": entry.config.garch_order,
                "volatility": result.volatility_model,
                "distribution": entry.config.distribution,
                "aic": entry.aic,
                "bic": entry.bic,
                "loglikelihood": result.information_criteria.get("loglikelihood", np.nan),
                "alpha": _extract_param(params, "alpha"),
                "gamma": _extract_param(params, "gamma"),
                "nu": float(params.get("nu", np.nan)),
                "passes_all": diagnostics.passes_all(),
                "parameters_significant": diagnostics.parameters_significant,
                "ljung_box_pvalue": diagnostics.ljung_box_pvalue,
                "arch_lm_pvalue": diagnostics.arch_lm_pvalue,
                "jarque_bera_pvalue": diagnostics.jarque_bera_pvalue,
            }
        )
    return rows


def run_optimizer(csv_path: Path, output_csv: Path, overwrite: bool = False) -> None:
    start_ts = time.time()
    prices = load_price_series(csv_path)
    log_returns = compute_log_returns(prices)
    print(f"Loaded {prices.shape[0]} prices from {csv_path}")
    print(f"Log returns mean: {log_returns.mean():.6f}, std: {log_returns.std():.6f}")

    configs = build_candidate_configs(d=1)
    ar_candidates, ma_candidates = suggest_orders_from_acf_pacf(log_returns, nlags=15, threshold=0.25)
    extended_configs = extend_with_acf_pacf(configs, ar_candidates, ma_candidates, d=1)
    print(f"Evaluating {len(extended_configs)} candidate configurations")

    optimizer = ARIMAGARCHOptimizer(
        significance=0.05,
        lb_lags=20,
        max_total_order=8,
        max_difference=1,
        evaluate_walk_forward=False,
        config_candidates=extended_configs,
        acf_lags=15,
        acf_threshold=0.25,
    )

    result = optimizer.fit(prices)
    forecast_preview = optimizer.forecast(5)
    print("Optimizer completed. Forecast preview (mean head):", forecast_preview["mean"][:3])

    candidates = list(optimizer.report.candidates)
    top_by_bic = sorted(candidates, key=lambda item: item.bic)[:10]
    rows = _collect_candidate_rows(top_by_bic)
    frame = pd.DataFrame(rows)
    if output_csv.exists() and not overwrite:
        raise FileExistsError(f"Refusing to overwrite existing file: {output_csv}")
    frame.to_csv(output_csv, index=False)

    best = rows[0] if rows else {}
    elapsed = time.time() - start_ts
    print(f"Top model summary: {json.dumps(best, default=str)}")
    print(f"Wrote top {len(rows)} models to {output_csv} in {elapsed/60:.2f} minutes")


if __name__ == "__main__":
    args = parse_args()
    run_optimizer(args.csv_path, args.output, overwrite=args.overwrite)
