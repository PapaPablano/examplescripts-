"""Feature engineering components for the option analysis platform."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Protocol

import numpy as np
import pandas as pd
from scipy.special import erf


class FeatureStep(Protocol):
    """Protocol for feature engineering steps."""

    def transform(self, frame: pd.DataFrame) -> pd.DataFrame:
        ...


@dataclass(slots=True)
class FeatureEngineer:
    """Apply a sequence of feature engineering steps to the data frame."""

    steps: Iterable[FeatureStep]

    def transform(self, frame: pd.DataFrame) -> pd.DataFrame:
        result = frame.copy()
        for step in self.steps:
            try:
                result = step.transform(result)
            except Exception as exc:  # pragma: no cover - defensive path
                step_name = type(step).__name__
                raise RuntimeError(f"Feature step '{step_name}' failed") from exc
        return result


@dataclass(slots=True)
class GreeksFeatureStep:
    """Compute option Greeks features from core inputs."""

    price_col: str = "underlying_price"
    strike_col: str = "strike"
    volatility_col: str = "implied_vol"
    rate_col: str = "risk_free_rate"
    time_to_expiry_col: str = "time_to_expiry"

    def transform(self, frame: pd.DataFrame) -> pd.DataFrame:
        required = [
            self.price_col,
            self.strike_col,
            self.volatility_col,
            self.rate_col,
            self.time_to_expiry_col,
        ]
        missing = set(required) - set(frame.columns)
        if missing:
            msg = f"Missing input columns for Greeks calculation: {sorted(missing)}"
            raise KeyError(msg)

        result = frame.copy()

        price = result[self.price_col].astype(float)
        strike = result[self.strike_col].astype(float)
        volatility = result[self.volatility_col].astype(float)
        rate = result[self.rate_col].astype(float)
        time_to_expiry = result[self.time_to_expiry_col].astype(float)

        if (price <= 0).any():
            idx = result.index[(price <= 0)].tolist()
            raise ValueError(f"Underlying price must be positive for Greeks calculation; invalid rows: {idx}")

        invalid_strike = strike <= 0
        if invalid_strike.any():
            idx = result.index[invalid_strike].tolist()
            raise ValueError(f"Strike must be positive for Greeks calculation; invalid rows: {idx}")

        if (volatility < 0).any():
            idx = result.index[(volatility < 0)].tolist()
            raise ValueError(f"Volatility must be non-negative; invalid rows: {idx}")

        if (time_to_expiry < 0).any():
            idx = result.index[(time_to_expiry < 0)].tolist()
            raise ValueError(f"Negative time_to_expiry detected; invalid rows: {idx}")

        non_finite = ~np.isfinite(price) | ~np.isfinite(strike) | ~np.isfinite(volatility)
        if non_finite.any():
            idx = result.index[non_finite].tolist()
            raise ValueError(f"Non-finite numeric inputs detected; invalid rows: {idx}")

        eps = np.finfo(float).eps
        safe_volatility = np.maximum(volatility, eps)
        safe_time = np.maximum(time_to_expiry, eps)

        moneyness = price / strike
        result["moneyness"] = moneyness

        safe_moneyness = np.clip(moneyness, eps, None)
        log_moneyness = np.log(safe_moneyness)
        result["log_moneyness"] = log_moneyness

        # Black-Scholes greeks for vanilla options
        sqrt_time = np.sqrt(safe_time)
        d1 = (log_moneyness + (rate + 0.5 * safe_volatility**2) * safe_time) / (safe_volatility * sqrt_time)
        d2 = d1 - safe_volatility * sqrt_time

        def _norm_cdf(x: np.ndarray) -> np.ndarray:
            return 0.5 * (1.0 + erf(x / np.sqrt(2.0)))

        def _norm_pdf(x: np.ndarray) -> np.ndarray:
            return (1.0 / np.sqrt(2.0 * np.pi)) * np.exp(-0.5 * x**2)

        call_delta = _norm_cdf(d1)
        put_delta = call_delta - 1.0
        discount_factor = np.exp(-rate * time_to_expiry)
        pdf = _norm_pdf(d1)
        safe_price = np.maximum(price, eps)

        gamma = pdf / (safe_price * safe_volatility * sqrt_time)
        vega = safe_price * pdf * sqrt_time
        theta_common = -(safe_price * pdf * safe_volatility) / (2.0 * sqrt_time)
        theta_call = theta_common - rate * strike * discount_factor * _norm_cdf(d2)
        theta_put = theta_common + rate * strike * discount_factor * _norm_cdf(-d2)

        result["discount_factor"] = discount_factor
        result["d1"] = d1
        result["d2"] = d2
        result["delta_call"] = call_delta
        result["delta_put"] = put_delta
        result["gamma"] = gamma
        result["vega"] = vega
        result["theta_call"] = theta_call
        result["theta_put"] = theta_put

        return result


@dataclass(slots=True)
class RollingStatFeatureStep:
    """Compute rolling statistics for target columns."""

    column: str
    window: int
    stats: Mapping[str, str]

    def transform(self, frame: pd.DataFrame) -> pd.DataFrame:
        if self.column not in frame:
            msg = f"Column '{self.column}' not found for rolling statistics"
            raise KeyError(msg)

        if self.window <= 0:
            raise ValueError("Rolling window must be strictly positive")

        result = frame.copy()
        rolling = result[self.column].rolling(self.window, min_periods=1)
        for feature_name, agg_name in self.stats.items():
            try:
                aggregator = getattr(rolling, agg_name)
            except AttributeError as exc:  # pragma: no cover - defensive
                raise ValueError(f"Unsupported rolling aggregation '{agg_name}'") from exc
            result[feature_name] = aggregator()
        return result
