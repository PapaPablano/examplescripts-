"""
Shim module exposing dashboard cache/session helpers under short path `core.cache_manager`.
"""

from main_production_system.dashboard.core.cache_manager import (  # type: ignore
    initialize_session_state,
    initialize_models_in_session,
)

__all__ = ["initialize_session_state", "initialize_models_in_session"]


