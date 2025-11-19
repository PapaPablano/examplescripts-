"""Tests for feature engineering components."""

import numpy as np
import pandas as pd
import pytest

from option_analysis.feature_engineering import (
    FeatureEngineer,
    GreeksFeatureStep,
    RollingStatFeatureStep,
)


def test_greeks_feature_step_outputs_expected_columns():
    frame = pd.DataFrame(
        {
            "underlying_price": [110.0],
            "strike": [100.0],
            "implied_vol": [0.2],
            "risk_free_rate": [0.01],
            "time_to_expiry": [0.5],
        }
    )

    step = GreeksFeatureStep()
    engineered = step.transform(frame)

    expected_cols = {
        "moneyness",
        "log_moneyness",
        "discount_factor",
        "d1",
        "d2",
        "delta_call",
        "delta_put",
        "gamma",
        "vega",
        "theta_call",
        "theta_put",
    }
    assert expected_cols.issubset(engineered.columns)
    assert np.isfinite(engineered[list(expected_cols)]).all().all()


def test_greeks_feature_step_rejects_invalid_strike():
    frame = pd.DataFrame(
        {
            "underlying_price": [110.0],
            "strike": [0.0],
            "implied_vol": [0.2],
            "risk_free_rate": [0.01],
            "time_to_expiry": [0.5],
        }
    )

    step = GreeksFeatureStep()

    with pytest.raises(ValueError, match="Strike must be positive"):
        step.transform(frame)


def test_greeks_feature_step_rejects_non_positive_price():
    frame = pd.DataFrame(
        {
            "underlying_price": [0.0],
            "strike": [100.0],
            "implied_vol": [0.2],
            "risk_free_rate": [0.01],
            "time_to_expiry": [0.5],
        }
    )

    step = GreeksFeatureStep()

    with pytest.raises(ValueError, match="Underlying price must be positive"):
        step.transform(frame)


def test_greeks_feature_step_handles_zero_time():
    frame = pd.DataFrame(
        {
            "underlying_price": [110.0],
            "strike": [100.0],
            "implied_vol": [0.2],
            "risk_free_rate": [0.01],
            "time_to_expiry": [0.0],
        }
    )

    step = GreeksFeatureStep()
    engineered = step.transform(frame)

    assert np.isfinite(engineered[["gamma", "vega", "theta_call", "theta_put"]]).all().all()


def test_feature_engineer_wraps_step_errors():
    class BrokenStep:
        def transform(self, frame: pd.DataFrame) -> pd.DataFrame:  # pragma: no cover - test double
            raise ValueError("boom")

    engineer = FeatureEngineer(steps=[BrokenStep()])

    with pytest.raises(RuntimeError, match="Feature step 'BrokenStep' failed"):
        engineer.transform(pd.DataFrame({"a": [1]}))


def test_rolling_stat_feature_step_validates_inputs():
    frame = pd.DataFrame({"value": np.arange(5, dtype=float)})
    step = RollingStatFeatureStep(column="value", window=3, stats={"rolling_mean": "mean"})

    engineered = step.transform(frame)

    assert "rolling_mean" in engineered
    assert np.isclose(engineered.loc[2, "rolling_mean"], np.mean([0.0, 1.0, 2.0]))

    with pytest.raises(ValueError, match="Rolling window must be strictly positive"):
        RollingStatFeatureStep(column="value", window=0, stats={"foo": "mean"}).transform(frame)

    with pytest.raises(ValueError, match="Unsupported rolling aggregation"):
        RollingStatFeatureStep(column="value", window=2, stats={"foo": "does_not_exist"}).transform(frame)
