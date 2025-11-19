"""
pages/config_page.py - Model tuning + thresholds (skeleton)
"""

import logging
import streamlit as st
from main_production_system.dashboard.core.data_pipeline import get_data_and_features
from main_production_system.dashboard.core.model_manager import get_model_status


logger = logging.getLogger(__name__)


def render():
    """Main render function for the Config page."""
    st.set_page_config(page_title="⚙️ Configuration", layout="wide")

    symbol = st.session_state.get("symbol", "AAPL")
    timeframe = st.session_state.get("timeframe", "1d")
    days = st.session_state.get("days", 30)
    models = st.session_state.get("models", {})

    model_status = get_model_status(models)

    st.title("⚙️ Model Configuration")

    with st.container():
        col1, col2 = st.columns([3, 1])
        with col1:
            st.subheader(f"Data: {symbol} | {timeframe} | {days}d")
        with col2:
            st.caption(f"📊 {model_status['message']}")

    try:
        df_raw, df_features = get_data_and_features(symbol, timeframe, days)
        logger.info(f"[config_page] Data loaded: {len(df_raw)} candles")
        _render_page_content(df_raw, df_features, models)
    except Exception as e:
        st.error(f"❌ Error loading data: {e}")
        logger.error(f"[config_page] {e}")


def _render_page_content(df_raw, df_features, models):
    """Page-specific rendering logic (placeholder)."""
    st.info("Controls for ensemble weights and thresholds coming soon.")


