"""
Shim module exposing dashboard data pipeline under short path `core.data_pipeline`.
"""

from main_production_system.dashboard.core.data_pipeline import (  # type: ignore
    load_market_data,
    load_and_engineer,
    validate_ohlcv,
    get_data_and_features,
    get_data_and_features_with_friendly_errors,
    get_provider_status_summary,
    AsyncDataPipeline,
    UserFriendlyError,
    load_es_and_stock_aligned,
)

__all__ = [
    "load_market_data",
    "load_and_engineer",
    "validate_ohlcv",
    "get_data_and_features",
    "get_data_and_features_with_friendly_errors",
    "get_provider_status_summary",
    "AsyncDataPipeline",
    "UserFriendlyError",
    "load_es_and_stock_aligned",
]


