"""
Shim module exposing dashboard feature engineering under short path `core.feature_engine`.
"""

from main_production_system.dashboard.core.feature_engine import (  # type: ignore
    engineer_features,
    validate_features,
    preprocess_ohlcv_data,
    normalize_features,
    add_lag_features,
    load_scalers,
    get_feature_info,
    display_feature_info,
)

__all__ = [
    "engineer_features",
    "validate_features",
    "preprocess_ohlcv_data",
    "normalize_features",
    "add_lag_features",
    "load_scalers",
    "get_feature_info",
    "display_feature_info",
]


