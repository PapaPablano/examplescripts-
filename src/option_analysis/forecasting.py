"""Forecasting utilities including ARIMA-GARCH models."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from arch import arch_model
from arch.unitroot import PhillipsPerron
from pandas.tseries.frequencies import to_offset
from scipy.stats import jarque_bera
from statsmodels.stats.diagnostic import acorr_ljungbox, het_arch
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.stattools import acf, adfuller, kpss, pacf

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class ARIMAGARCHResult:
    """Container for fitted ARIMA-GARCH components and metadata."""

    arima_result: object
    garch_result: object
    training_returns: pd.Series
    scale_factor: float = 1.0
    information_criteria: Dict[str, float] = field(default_factory=dict)
    volatility_model: str = "GARCH"
    garch_order: Tuple[int, ...] = field(default_factory=tuple)

    def forecast(self, horizon: int) -> Dict[str, np.ndarray]:
        if horizon <= 0:
            raise ValueError("Forecast horizon must be positive")

        arima_forecast = self.arima_result.forecast(steps=horizon)
        garch_forecast = self.garch_result.forecast(horizon=horizon, reindex=False)

        if hasattr(garch_forecast, "variance"):
            variance = garch_forecast.variance.values[-1]
        else:  # pragma: no cover - defensive fallback
            variance = np.asarray(garch_forecast)

        scale = self.scale_factor if self.scale_factor else 1.0
        volatility = np.sqrt(np.maximum(variance, 0.0)) / scale
        return {
            "mean": np.asarray(arima_forecast) / scale,
            "volatility": volatility,
        }


@dataclass(slots=True)
class ARIMAGARCHForecaster:
    """ARIMA-GARCH forecaster operating on log returns."""

    arima_order: tuple[int, int, int] = (1, 1, 1)
    garch_order: tuple[int, ...] = (1, 1)
    distribution: str = "normal"
    volatility: str = "GARCH"
    power: float | None = None
    _result: Optional[ARIMAGARCHResult] = field(init=False, default=None)

    def fit(self, series: pd.Series) -> ARIMAGARCHResult:
        if series is None or series.empty:
            raise ValueError("Input series must be non-empty")

        clean_series = series.dropna().astype(float)

        freq_offset = None
        arima_freq = None
        if isinstance(clean_series.index, pd.DatetimeIndex):
            inferred = pd.infer_freq(clean_series.index)
            if inferred:
                freq_offset = to_offset(inferred)
                arima_freq = freq_offset
            else:
                diffs = clean_series.index.to_series().diff().dropna()
                if not diffs.empty:
                    median_delta = diffs.median()
                    if pd.notna(median_delta) and median_delta != pd.Timedelta(0):
                        freq_offset = to_offset(median_delta)
                        if diffs.nunique() == 1:
                            arima_freq = freq_offset
            if arima_freq is not None and clean_series.index.freq is None:
                try:
                    clean_series.index.freq = arima_freq
                except (ValueError, TypeError):  # pragma: no cover - fallback when inference fails
                    pass

        # Use log returns for ARIMA-GARCH (not percentage returns)
        # r_t = log(price_t / price_{t-1})
        returns = compute_log_returns(clean_series)
        if isinstance(returns.index, pd.DatetimeIndex) and returns.index.freq is None and arima_freq is not None:
            try:
                returns.index.freq = arima_freq
            except (ValueError, TypeError):  # pragma: no cover - fallback when inference fails
                pass
        if returns.empty:
            raise ValueError("Unable to compute returns from supplied series")

        scale_factor = 100.0
        scaled_returns = returns * scale_factor

        arima = ARIMA(scaled_returns, order=self.arima_order, freq=arima_freq)
        arima_result = arima.fit()

        residuals = arima_result.resid.dropna()
        if residuals.empty:
            raise ValueError("ARIMA residuals are empty; cannot fit GARCH")

        # Check residual stationarity (Issue 2)
        try:
            adf_result = adfuller(residuals)
            if adf_result[1] > 0.05:
                logger.warning(
                    f"ARIMA residuals non-stationary (ADF p={adf_result[1]:.4f}). "
                    "GARCH fit may be unreliable. Consider adjusting ARIMA order."
                )
        except Exception as e:
            logger.debug(f"Could not perform residual stationarity test: {e}")

        if len(self.garch_order) == 2:
            p, q = self.garch_order
            o = 0
        elif len(self.garch_order) == 3:
            p, o, q = self.garch_order
        else:
            raise ValueError("garch_order must have length 2 (p, q) or 3 (p, o, q)")

        # Improved GARCH rescaling (Issue 1)
        # Use rescale=True for heavy-tailed distributions (Student-t, skewed-t)
        # Use rescale=False for normal distribution
        should_rescale = self.distribution in ["t", "skewt", "ged"]

        garch_kwargs: Dict[str, object] = {
            "vol": self.volatility,
            "p": p,
            "o": o,
            "q": q,
            "dist": self.distribution,
            "rescale": should_rescale,
        }
        if self.power is not None:
            garch_kwargs["power"] = self.power

        garch = arch_model(residuals, **garch_kwargs)
        garch_result = garch.fit(disp="off")

        info = {
            "aic": float(getattr(garch_result, "aic", np.nan)),
            "bic": float(getattr(garch_result, "bic", np.nan)),
            "loglikelihood": float(getattr(garch_result, "loglikelihood", np.nan)),
        }
        logger.info(
            "GARCH diagnostics: vol=%s order=%s dist=%s rescale=%s AIC=%.3f BIC=%.3f LogLik=%.3f",
            self.volatility,
            self.garch_order,
            self.distribution,
            should_rescale,
            info["aic"],
            info["bic"],
            info["loglikelihood"],
        )

        self._result = ARIMAGARCHResult(
            arima_result=arima_result,
            garch_result=garch_result,
            training_returns=scaled_returns,  # Store scaled returns for consistency
            scale_factor=scale_factor,
            information_criteria=info,
            volatility_model=self.volatility,
            garch_order=self.garch_order,
        )
        return self._result

    def forecast(self, horizon: int) -> Dict[str, np.ndarray]:
        if self._result is None:
            raise RuntimeError("Model must be fit before forecasting")
        return self._result.forecast(horizon)

    @property
    def result(self) -> ARIMAGARCHResult:
        if self._result is None:
            raise RuntimeError("Model is not fit")
        return self._result

    @classmethod
    def from_config(cls, config: "ARIMAGARCHConfig") -> "ARIMAGARCHForecaster":
        return cls(
            arima_order=config.arima_order,
            garch_order=config.garch_order,
            distribution=config.distribution,
            volatility=config.volatility,
            power=config.power,
        )


@dataclass(slots=True)
class StationarityReport:
    """Report summarizing unit root and stationarity diagnostics."""

    adf_pvalue: float
    adf_stationary: bool
    kpss_pvalue: float
    kpss_stationary: bool
    pp_pvalue: float
    pp_stationary: bool
    difference_order: int = 0

    @property
    def stationary(self) -> bool:
        """Return True when unit root tests agree or majority supports stationarity.

        The Augmented Dickey-Fuller (ADF) and Phillips-Perron (PP) tests target unit
        roots directly and are treated as the primary decision rule. When both
        indicate stationarity we accept the series as stationary even if KPSS
        disagrees. Otherwise, fall back to a simple majority vote across the three
        diagnostics to remain resilient to noisy outcomes.
        """

        if self.adf_stationary and self.pp_stationary:
            return True

        votes = int(self.adf_stationary) + int(self.kpss_stationary) + int(self.pp_stationary)
        return votes >= 2


@dataclass(slots=True)
class ARIMAGARCHConfig:
    arima_order: tuple[int, int, int]
    garch_order: tuple[int, ...]
    distribution: str = "normal"
    volatility: str = "GARCH"
    power: float | None = None

    @property
    def total_order(self) -> int:
        return sum(self.arima_order)


@dataclass(slots=True)
class ModelDiagnostics:
    parameter_pvalues: Dict[str, float]
    ljung_box_pvalue: float
    arch_lm_pvalue: float
    jarque_bera_pvalue: float
    ljung_box_pass: bool
    arch_lm_pass: bool
    jarque_bera_pass: bool
    parameters_significant: bool

    def passes_all(self) -> bool:
        return (
            self.parameters_significant
            and self.ljung_box_pass
            and self.arch_lm_pass
            and self.jarque_bera_pass
        )


@dataclass(slots=True)
class GridSearchResult:
    config: ARIMAGARCHConfig
    aic: float
    bic: float
    diagnostics: ModelDiagnostics
    forecaster: ARIMAGARCHForecaster


@dataclass(slots=True)
class OptimizationReport:
    stationarity: StationarityReport
    best_result: GridSearchResult
    candidates: List[GridSearchResult]
    walk_forward: Optional[WalkForwardMetrics]


@dataclass(slots=True)
class WalkForwardMetrics:
    rmse: float
    mae: float
    mape: float
    r_squared: float
    directional_accuracy: float
    predictions: pd.DataFrame


def compute_log_returns(series: pd.Series) -> pd.Series:
    returns = np.log(series.astype(float) / series.astype(float).shift(1))
    returns = returns.dropna()
    return returns


def _safe_adf(series: pd.Series) -> float:
    try:
        return float(adfuller(series.dropna(), autolag="AIC")[1])
    except Exception:
        return float("nan")


def _safe_kpss(series: pd.Series) -> float:
    try:
        _, pvalue, *_ = kpss(series.dropna(), regression="c", nlags="auto")
        return float(pvalue)
    except Exception:
        return float("nan")


def _safe_pp(series: pd.Series) -> float:
    try:
        return float(PhillipsPerron(series.dropna()).pvalue)
    except Exception:
        return float("nan")


def compute_log_returns(series: pd.Series) -> pd.Series:
    """
    Compute log returns from price series.
    
    Formula: r_t = log(price_t / price_{t-1})
    
    Args:
        series: Price series
        
    Returns:
        Log returns series (first value will be NaN)
    """
    return np.log(series / series.shift(1)).dropna()


def run_stationarity_tests(
    series: pd.Series,
    *,
    significance: float = 0.05,
    max_difference: int = 1,
) -> tuple[pd.Series, StationarityReport]:
    cleaned = series.dropna().astype(float)
    if cleaned.empty:
        raise ValueError("Series is empty; cannot evaluate stationarity")

    current = cleaned.copy()
    for diff in range(max_difference + 1):
        adf_p = _safe_adf(current)
        kpss_p = _safe_kpss(current)
        pp_p = _safe_pp(current)

        report = StationarityReport(
            adf_pvalue=adf_p,
            adf_stationary=bool(adf_p < significance) if not np.isnan(adf_p) else False,
            kpss_pvalue=kpss_p,
            kpss_stationary=bool(kpss_p > significance) if not np.isnan(kpss_p) else False,
            pp_pvalue=pp_p,
            pp_stationary=bool(pp_p < significance) if not np.isnan(pp_p) else False,
            difference_order=diff,
        )
        if report.stationary or diff == max_difference:
            return current, report
        current = current.diff().dropna()
    return current, report


def suggest_orders_from_acf_pacf(
    returns: pd.Series,
    *,
    nlags: int = 10,
    threshold: float = 0.2,
) -> tuple[List[int], List[int]]:
    if returns.empty:
        return [], []
    pacf_values = pacf(returns, nlags=nlags, method="ywm", alpha=None)
    acf_values = acf(returns, nlags=nlags, alpha=None)
    ar_candidates = [lag for lag, value in enumerate(pacf_values[1:], start=1) if abs(value) > threshold]
    ma_candidates = [lag for lag, value in enumerate(acf_values[1:], start=1) if abs(value) > threshold]
    return ar_candidates[:3], ma_candidates[:3]


def prioritized_configurations(d: int = 1) -> List[ARIMAGARCHConfig]:
    base_configs = [
        ARIMAGARCHConfig((1, d, 1), (1, 1)),
        ARIMAGARCHConfig((0, d, 1), (1, 1)),
        ARIMAGARCHConfig((1, d, 0), (1, 1)),
        ARIMAGARCHConfig((2, d, 1), (1, 1)),
        ARIMAGARCHConfig((1, d, 2), (1, 1)),
        ARIMAGARCHConfig((2, d, 2), (1, 1)),
        ARIMAGARCHConfig((1, d, 1), (1, 2)),
        ARIMAGARCHConfig((1, d, 1), (2, 1)),
        ARIMAGARCHConfig((3, d, 1), (1, 1)),
    ]

    volatility_variants = [
        ARIMAGARCHConfig((1, d, 1), (1, 0, 1), volatility="EGARCH"),
        ARIMAGARCHConfig((1, d, 1), (1, 1, 1)),
        ARIMAGARCHConfig((1, d, 1), (1, 1), distribution="studentst"),
    ]

    configs = base_configs + volatility_variants
    seen: set[tuple[tuple[int, int, int], tuple[int, ...], str, str, float | None]] = set()
    unique: List[ARIMAGARCHConfig] = []
    for cfg in configs:
        key = (cfg.arima_order, cfg.garch_order, cfg.distribution, cfg.volatility, cfg.power)
        if key not in seen:
            seen.add(key)
            unique.append(cfg)
    return unique


def extend_with_acf_pacf(
    base_configs: Sequence[ARIMAGARCHConfig],
    ar_candidates: Sequence[int],
    ma_candidates: Sequence[int],
    *,
    d: int = 1,
) -> List[ARIMAGARCHConfig]:
    configs = list(base_configs)
    for p in ar_candidates:
        configs.append(ARIMAGARCHConfig((p, d, 1), (1, 1)))
    for q in ma_candidates:
        configs.append(ARIMAGARCHConfig((1, d, q), (1, 1)))
    seen: set[tuple[tuple[int, int, int], tuple[int, ...], str, str, float | None]] = set()
    deduped: List[ARIMAGARCHConfig] = []
    for cfg in configs:
        key = (cfg.arima_order, cfg.garch_order, cfg.distribution, cfg.volatility, cfg.power)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(cfg)
    return deduped


def _collect_param_pvalues(arima_result, garch_result) -> Dict[str, float]:
    pvalues: Dict[str, float] = {}
    for name, value in arima_result.pvalues.items():
        pvalues[f"arima_{name}"] = float(value)
    for name, value in zip(garch_result.params.index, garch_result.pvalues):
        pvalues[f"garch_{name}"] = float(value)
    return pvalues


def _diagnose_model(
    model_result: ARIMAGARCHResult,
    *,
    significance: float = 0.05,
    lb_lags: int = 20,
) -> ModelDiagnostics:
    arima_res = model_result.arima_result
    garch_res = model_result.garch_result
    residuals = arima_res.resid.dropna()
    if len(residuals) < 5:
        raise ValueError("Residuals are empty; cannot run diagnostics")

    lag = max(1, min(lb_lags, len(residuals) - 1))
    ljung = acorr_ljungbox(residuals, lags=[lag], return_df=True)
    ljung_pvalue = float(ljung.iloc[-1]["lb_pvalue"])

    arch_stat, arch_pvalue, _, _ = het_arch(residuals, nlags=lag)
    _ = arch_stat

    jb_stat, jb_pvalue = jarque_bera(residuals.dropna())
    _ = jb_stat

    pvalues = _collect_param_pvalues(arima_res, garch_res)
    parameters_significant = all(not np.isnan(p) and p < significance for p in pvalues.values())

    return ModelDiagnostics(
        parameter_pvalues=pvalues,
        ljung_box_pvalue=ljung_pvalue,
        arch_lm_pvalue=float(arch_pvalue),
        jarque_bera_pvalue=float(jb_pvalue),
        ljung_box_pass=bool(ljung_pvalue > significance),
        arch_lm_pass=bool(arch_pvalue > significance),
        jarque_bera_pass=bool(jb_pvalue > significance),
        parameters_significant=parameters_significant,
    )


class ARIMAGARCHGridSearch:
    def __init__(
        self,
        configs: Sequence[ARIMAGARCHConfig],
        *,
        significance: float = 0.05,
        lb_lags: int = 20,
        max_total_order: int = 10,
    ) -> None:
        self.configs = [cfg for cfg in configs if cfg.total_order <= max_total_order]
        if not self.configs:
            raise ValueError("No valid configurations supplied to grid search")
        self.significance = significance
        self.lb_lags = lb_lags

    def evaluate(self, series: pd.Series) -> List[GridSearchResult]:
        cleaned = series.dropna().astype(float)
        if len(cleaned) < 50:
            raise ValueError("Series must contain at least 50 observations for grid search")

        results: List[GridSearchResult] = []
        for config in self.configs:
            try:
                forecaster = ARIMAGARCHForecaster.from_config(config)
                fitted = forecaster.fit(cleaned)
                diagnostics = _diagnose_model(forecaster.result, significance=self.significance, lb_lags=self.lb_lags)

                params = fitted.arima_result.params.size + fitted.garch_result.params.size
                total_ll = float(fitted.arima_result.llf + fitted.garch_result.loglikelihood)
                n_obs = len(fitted.training_returns)
                aic = -2 * total_ll + 2 * params
                bic = -2 * total_ll + params * np.log(n_obs)

                results.append(
                    GridSearchResult(
                        config=config,
                        aic=aic,
                        bic=bic,
                        diagnostics=diagnostics,
                        forecaster=forecaster,
                    )
                )
            except Exception:
                continue
        results.sort(key=lambda item: (not item.diagnostics.passes_all(), item.aic))
        return results


class WalkForwardValidator:
    def __init__(
        self,
        *,
        initial_window: int = 500,
        horizon: int = 1,
        window_type: str = "expanding",
        step_size: int = 1,
    ) -> None:
        if initial_window <= horizon:
            raise ValueError("Initial window must exceed forecast horizon")
        if window_type not in {"expanding", "rolling"}:
            raise ValueError("window_type must be 'expanding' or 'rolling'")
        if step_size <= 0:
            raise ValueError("step_size must be positive")
        self.initial_window = initial_window
        self.horizon = horizon
        self.window_type = window_type
        self.step_size = step_size

    def evaluate(self, prices: pd.Series, config: ARIMAGARCHConfig) -> WalkForwardMetrics:
        series = prices.dropna().astype(float)
        if len(series) <= self.initial_window + self.horizon:
            raise ValueError("Insufficient data for walk-forward validation")

        rows: List[Dict[str, float]] = []
        indices = range(self.initial_window, len(series) - self.horizon + 1, self.step_size)
        for idx in indices:
            if self.window_type == "expanding":
                train_slice = series.iloc[: idx].copy()
            else:
                start = max(0, idx - self.initial_window)
                train_slice = series.iloc[start:idx].copy()

            forecaster = ARIMAGARCHForecaster.from_config(config)
            fitted = forecaster.fit(train_slice)
            forecast = forecaster.forecast(self.horizon)

            predicted_return = float(forecast["mean"][0])
            last_price = float(train_slice.iloc[-1])
            # Convert scaled log return back to price: price_t = price_{t-1} * exp(return / scale_factor)
            predicted_price = float(last_price * np.exp(predicted_return / 100.0))

            actual_price = float(series.iloc[idx])
            actual_prev = float(series.iloc[idx - 1])
            timestamp = series.index[idx]

            rows.append(
                {
                    "timestamp": timestamp,
                    "actual_price": actual_price,
                    "predicted_price": predicted_price,
                    "predicted_return": predicted_return,
                    # Scale actual log return to match model scale factor
                    "actual_return": float(np.log(actual_price / actual_prev) * 100.0) if actual_prev != 0 else 0.0,
                }
            )

        prediction_frame = pd.DataFrame(rows)
        if prediction_frame.empty:
            raise ValueError("Walk-forward validation produced no predictions")

        errors = prediction_frame["predicted_price"] - prediction_frame["actual_price"]
        mae = float(np.abs(errors).mean())
        rmse = float(np.sqrt((errors**2).mean()))

        with np.errstate(divide="ignore", invalid="ignore"):
            mape_values = np.abs(errors) / prediction_frame["actual_price"].replace(0, np.nan)
        mape = float(mape_values.dropna().mean()) if not mape_values.dropna().empty else float("nan")

        actual = prediction_frame["actual_price"]
        predicted = prediction_frame["predicted_price"]
        ss_res = float(((predicted - actual) ** 2).sum())
        ss_tot = float(((actual - actual.mean()) ** 2).sum())
        r_squared = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")

        actual_direction = np.sign(prediction_frame["actual_return"])
        predicted_direction = np.sign(prediction_frame["predicted_return"])
        mask = prediction_frame["actual_return"].notna() & prediction_frame["predicted_return"].notna()
        if not mask.any():
            directional_accuracy = float("nan")
        else:
            directional_accuracy = float((actual_direction[mask] == predicted_direction[mask]).mean())

        return WalkForwardMetrics(
            rmse=rmse,
            mae=mae,
            mape=mape,
            r_squared=r_squared,
            directional_accuracy=directional_accuracy,
            predictions=prediction_frame,
        )


@dataclass(slots=True)
class ARIMAGARCHOptimizer:
    significance: float = 0.05
    lb_lags: int = 20
    max_total_order: int = 10
    max_difference: int = 1
    evaluate_walk_forward: bool = True
    walk_initial_window: Optional[int] = None
    walk_horizon: int = 1
    walk_window_type: str = "expanding"
    walk_step_size: int = 1
    acf_lags: int = 10
    acf_threshold: float = 0.2
    config_candidates: Optional[Sequence[ARIMAGARCHConfig]] = None

    _forecaster: Optional[ARIMAGARCHForecaster] = field(init=False, default=None)
    _result: Optional[ARIMAGARCHResult] = field(init=False, default=None)
    _report: Optional[OptimizationReport] = field(init=False, default=None)

    def fit(self, series: pd.Series) -> ARIMAGARCHResult:
        cleaned = series.dropna().astype(float)
        if cleaned.empty:
            raise ValueError("Series is empty; cannot fit optimizer")

        returns = compute_log_returns(cleaned)
        stationary_returns, stationarity = run_stationarity_tests(
            returns,
            significance=self.significance,
            max_difference=self.max_difference,
        )
        difference_order = min(stationarity.difference_order, self.max_difference)

        base_configs = list(self.config_candidates) if self.config_candidates else prioritized_configurations(d=difference_order)
        ar_candidates, ma_candidates = suggest_orders_from_acf_pacf(
            stationary_returns,
            nlags=self.acf_lags,
            threshold=self.acf_threshold,
        )
        candidate_configs = extend_with_acf_pacf(
            base_configs,
            ar_candidates,
            ma_candidates,
            d=difference_order,
        )

        grid = ARIMAGARCHGridSearch(
            candidate_configs,
            significance=self.significance,
            lb_lags=self.lb_lags,
            max_total_order=self.max_total_order,
        )
        candidate_results = grid.evaluate(cleaned)
        if not candidate_results:
            raise RuntimeError("No viable ARIMA-GARCH configurations succeeded")

        passing = [result for result in candidate_results if result.diagnostics.passes_all()]
        chosen = passing[0] if passing else candidate_results[0]

        self._forecaster = ARIMAGARCHForecaster.from_config(chosen.config)
        fitted = self._forecaster.fit(cleaned)
        diagnostics = _diagnose_model(self._forecaster.result, significance=self.significance, lb_lags=self.lb_lags)
        params = fitted.arima_result.params.size + fitted.garch_result.params.size
        total_ll = float(fitted.arima_result.llf + fitted.garch_result.loglikelihood)
        n_obs = len(fitted.training_returns)
        aic = -2 * total_ll + 2 * params
        bic = -2 * total_ll + params * np.log(n_obs)
        best_result = GridSearchResult(
            config=chosen.config,
            aic=aic,
            bic=bic,
            diagnostics=diagnostics,
            forecaster=self._forecaster,
        )

        walk_metrics: Optional[WalkForwardMetrics] = None
        if self.evaluate_walk_forward:
            initial_window = self.walk_initial_window or max(100, int(len(cleaned) * 0.6))
            initial_window = min(initial_window, len(cleaned) - self.walk_horizon - 1)
            if initial_window > self.walk_horizon and (len(cleaned) - initial_window) > self.walk_horizon:
                try:
                    validator = WalkForwardValidator(
                        initial_window=initial_window,
                        horizon=self.walk_horizon,
                        window_type=self.walk_window_type,
                        step_size=self.walk_step_size,
                    )
                    walk_metrics = validator.evaluate(cleaned, best_result.config)
                except Exception:
                    walk_metrics = None

        self._result = self._forecaster.result
        self._report = OptimizationReport(
            stationarity=stationarity,
            best_result=best_result,
            candidates=candidate_results,
            walk_forward=walk_metrics,
        )
        return self._result

    def forecast(self, horizon: int) -> Dict[str, np.ndarray]:
        if self._forecaster is None:
            raise RuntimeError("Optimizer must be fit before forecasting")
        return self._forecaster.forecast(horizon)

    @property
    def report(self) -> OptimizationReport:
        if self._report is None:
            raise RuntimeError("Optimizer has not been fit")
        return self._report


@dataclass(slots=True)
class ESConditionalARIMAGARCHForecaster:
    """
    Wrapper class for ES-Conditional ARIMA-GARCH that is compatible with existing pipeline.
    
    This class wraps the ESConditionalARIMAGARCH model to provide compatibility
    with the existing ARIMAGARCHForecaster interface.
    """
    
    arima_order: tuple[int, int, int] = (1, 1, 1)
    garch_order: tuple[int, ...] = (1, 1)
    distribution: str = "normal"
    volatility: str = "GARCH"
    stock_symbol: str = "CRWD"
    _result: Optional[ARIMAGARCHResult] = field(init=False, default=None)
    _es_model: Optional[object] = field(init=False, default=None)
    
    def __post_init__(self):
        """Initialize ES-Conditional model."""
        try:
            from core.volatility_models.es_conditional_arima_garch import ESConditionalARIMAGARCH
            self._es_model = ESConditionalARIMAGARCH(
                stock_symbol=self.stock_symbol,
                arima_order=self.arima_order,
                garch_order=self.garch_order
            )
        except ImportError as e:
            logger.warning(f"ES-Conditional model not available: {e}")
            self._es_model = None
    
    def fit(self, series: pd.Series) -> ARIMAGARCHResult:
        """
        Fit ES-Conditional ARIMA-GARCH model.
        
        Args:
            series: Stock price series
            
        Returns:
            ARIMAGARCHResult compatible with existing interface
        """
        if self._es_model is None:
            raise RuntimeError("ES-Conditional model not available. Check imports.")
        
        # Fetch data and fit
        stock_returns, es_returns = self._es_model.fetch_data(days=252)
        
        if stock_returns is None or es_returns is None:
            raise ValueError("Failed to fetch ES/stock data for ES-Conditional model")
        
        # Fit model
        success = self._es_model.fit(stock_returns, es_returns)
        
        if not success:
            raise RuntimeError("ES-Conditional model fitting failed")
        
        # Create compatible result object
        # Note: We need to adapt the ES model results to match ARIMAGARCHResult interface
        # This is a simplified wrapper - full integration would require more adaptation
        self._result = ARIMAGARCHResult(
            arima_result=self._es_model.arima_results,
            garch_result=self._es_model.garch_results,
            training_returns=stock_returns,
            scale_factor=1.0,
            information_criteria={
                'aic': float(self._es_model.arima_results.aic),
                'bic': float(self._es_model.arima_results.bic),
            },
            volatility_model=self.volatility,
            garch_order=self.garch_order
        )
        
        return self._result
    
    def forecast(self, horizon: int) -> Dict[str, np.ndarray]:
        """
        Generate forecast using ES-Conditional model.
        
        Note: This requires ES forecast returns which should be provided externally.
        For now, this is a placeholder that uses the standard ARIMA-GARCH forecast.
        
        Args:
            horizon: Forecast horizon
            
        Returns:
            Dict with 'mean' and 'volatility' arrays
        """
        if self._result is None:
            raise RuntimeError("Model must be fit before forecasting")
        
        # Use standard forecast from ARIMA-GARCH result
        return self._result.forecast(horizon)
    
    @property
    def result(self) -> ARIMAGARCHResult:
        """Get the fitted model result."""
        if self._result is None:
            raise RuntimeError("Model is not fit")
        return self._result
    
    def forecast_with_es(self, es_forecast_returns, steps: int = 5) -> Optional[Dict]:
        """
        Forecast stock given ES forecast returns.
        
        This is the ES-Conditional specific method that uses ES forecast.
        
        Args:
            es_forecast_returns: Forecasted ES returns
            steps: Number of steps to forecast
            
        Returns:
            Dict with forecast results including ES-specific fields
        """
        if self._es_model is None or self._es_model.arima_results is None:
            raise RuntimeError("ES-Conditional model not fitted")
        
        return self._es_model.forecast_with_es(es_forecast_returns, steps=steps)