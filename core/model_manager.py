"""
Shim module exposing dashboard model manager under short path `core.model_manager`.
"""

from main_production_system.dashboard.core.model_manager import (  # type: ignore
    load_ml_models,
    get_model_status,
    prepare_features_for_inference,
    predict_signal,
    batch_predict_signals,
    signal_to_action,
    format_prediction_result,
    train_model,
)

__all__ = [
    "load_ml_models",
    "get_model_status",
    "prepare_features_for_inference",
    "predict_signal",
    "batch_predict_signals",
    "signal_to_action",
    "format_prediction_result",
    "train_model",
]
