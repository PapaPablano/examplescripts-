#!/usr/bin/env python3
"""
Kaggle-Inspired Trading Dashboard
Main Streamlit Application

Three-tier architecture: Data → Model → Presentation
Clean, modular design with interactive visualizations
"""

import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
from datetime import datetime
from typing import Tuple

from kaggle_inspired_dashboard.api.api_handler import APIHandler
from kaggle_inspired_dashboard.config import config
from kaggle_inspired_dashboard.data.data_service import DataService
from kaggle_inspired_dashboard.models.model_service import ModelService
from kaggle_inspired_dashboard.data.feature_engineering import (
    FeatureEngineer,
)  # noqa: F401 (imported for potential future direct use)
from kaggle_inspired_dashboard.components.charts import (
    create_candlestick_with_predictions,
)

# Configure logging with enhanced logging system
try:
    from kaggle_inspired_dashboard.logging_config import (
        setup_logging,
        get_logger,
        LogContext,
    )

    setup_logging(log_level="INFO", log_file="dashboard.log")
    logger = get_logger(__name__)
except ImportError:
    import logging

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    logger = logging.getLogger(__name__)
    LogContext = None  # Fallback if logging_config not available

# Critical Fixes Imports (Phase 2 Integration)
try:
    from kaggle_inspired_dashboard.models.train_ensemble import train_with_all_fixes
    from kaggle_inspired_dashboard.models.direct_forecaster import DirectForecaster
    from kaggle_inspired_dashboard.components.forecast_chart import (
        create_forecast_chart,
        create_prediction_cards,
        create_prediction_table,
    )
    from kaggle_inspired_dashboard.monitoring.drift_detector import DriftDetector

    CRITICAL_FIXES_AVAILABLE = True
    logger.info("✅ Critical fixes modules loaded successfully")
except ImportError as e:
    CRITICAL_FIXES_AVAILABLE = False
    logger.warning(
        f"Critical fixes not available - some features will be disabled: {e}"
    )

# Page configuration
st.set_page_config(
    page_title=config.dashboard.title,
    page_icon=config.dashboard.page_icon,
    layout=config.dashboard.layout,
    initial_sidebar_state="expanded",
)

# Custom CSS for Kaggle-inspired theme
KAGGLE_THEME = f"""
<style>
    .main {{
        background-color: {config.dashboard.background_dark};
    }}
    .stApp {{
        background-color: {config.dashboard.background_dark};
    }}
    h1, h2, h3 {{
        color: {config.dashboard.primary_color};
    }}
    .metric-card {{
        background-color: {config.dashboard.surface_dark};
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid {config.dashboard.primary_color};
    }}
</style>
"""
st.markdown(KAGGLE_THEME, unsafe_allow_html=True)


@st.cache_resource
def get_api_handler():
    """Initialize API handler (cached across reruns)."""
    return APIHandler()


@st.cache_resource
def get_services() -> Tuple[DataService, ModelService]:
    """Return cached DataService & ModelService instances."""
    return DataService(), ModelService()


@st.cache_data(ttl=300)
def load_features(symbol: str, timeframe: str, lookback_days: int) -> pd.DataFrame:
    """Fetch + engineer features (advanced) for a single symbol."""
    ds, _ = get_services()
    df = ds.fetch_and_process(
        symbol, timeframe=timeframe, lookback_days=lookback_days, advanced=True
    )
    return df


def render_header():
    """Render dashboard header."""
    st.title(f"{config.dashboard.page_icon} {config.dashboard.title}")
    st.markdown("**ML-Powered Market Analysis with Ensemble Predictions**")
    st.divider()


def render_sidebar():
    """Render sidebar controls."""
    st.sidebar.header("📱 Navigation")

    page = st.sidebar.radio(
        "Select Page",
        ["Dashboard", "Ultimate Analysis"],
        index=0,
        help="Choose between standard dashboard and ultimate analysis page",
    )

    st.sidebar.divider()
    st.sidebar.header("⚙️ Configuration")

    view_mode = st.sidebar.radio(
        "View Mode",
        ["Multi-Symbol Analysis", "Single Symbol Quick Analysis"],
        index=0,
        help="Choose between multi-symbol batch analysis and a lightweight single symbol ML view.",
    )

    # Symbol input
    symbols_input = st.sidebar.text_input(
        "Stock Symbols", value="AAPL,MSFT,GOOGL", help="Comma-separated stock symbols"
    )
    symbols = [s.strip().upper() for s in symbols_input.split(",") if s.strip()]

    # Timeframe selection
    timeframe = st.sidebar.selectbox(
        "Timeframe", options=["1d", "4h", "1h"], index=0, help="Data resolution"
    )

    # Lookback period
    lookback_days = st.sidebar.slider(
        "Lookback Days",
        min_value=30,
        max_value=365,
        value=180,
        step=30,
        help="Historical data window",
    )

    st.sidebar.divider()

    # API options
    st.sidebar.subheader("API Options")
    use_api = st.sidebar.checkbox(
        "Use REST API for predictions", value=False, help="Calls FastAPI /predict"
    )
    api_base = st.sidebar.text_input(
        "API Base URL",
        value="http://127.0.0.1:8000",
        help="Set to running FastAPI server base URL",
        disabled=not use_api,
    )

    st.sidebar.divider()

    # Actions
    col1, col2 = st.sidebar.columns(2)
    with col1:
        analyze_btn = st.button("🔍 Analyze", type="primary", use_container_width=True)
    with col2:
        clear_cache_btn = st.button("🗑️ Clear Cache", use_container_width=True)

    # Info
    st.sidebar.divider()
    st.sidebar.info(
        f"**Environment:** {config.env}  \n"
        f"**Cache TTL:** {config.data.refresh_interval}s  \n"
        f"**Models:** {', '.join(config.model.ensemble_weights.keys() if config.model.ensemble_weights else [])}"
    )

    # Critical Fixes Status (Phase 2 Integration)
    st.sidebar.divider()
    st.sidebar.subheader("🎯 M5 Kaggle Fixes")
    with st.sidebar.expander("✅ Active Features"):
        st.markdown(
            """
        - **Fix #1:** LightGBM linear_tree=True
        - **Fix #2:** Walk-Forward CV
        - **Fix #3:** Drift Detection
        - **Fix #5:** Direct Forecasting
        """
        )
        st.caption("Integrated from M5 Kaggle winners")

    return {
        "page": page,
        "symbols": symbols,
        "timeframe": timeframe,
        "lookback_days": lookback_days,
        "analyze": analyze_btn,
        "clear_cache": clear_cache_btn,
        "view_mode": view_mode,
        "use_api": use_api,
        "api_base": api_base,
    }


def render_price_chart(symbol: str, data: dict):
    """Render price chart with predictions."""
    if data is None:
        st.warning(f"No data available for {symbol}")
        return

    raw_data = data.get("raw_data")
    predictions = data.get("predictions", {})

    if raw_data is None or raw_data.empty:
        st.warning(f"No chart data for {symbol}")
        return

    # Create subplot with volume
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.05,
        subplot_titles=(f"{symbol} - Price & Predictions", "Volume"),
        row_heights=[0.7, 0.3],
    )

    # Candlestick chart
    fig.add_trace(
        go.Candlestick(
            x=raw_data.index,
            open=raw_data["open"],
            high=raw_data["high"],
            low=raw_data["low"],
            close=raw_data["close"],
            name="Price",
            increasing_line_color=config.dashboard.success_color,
            decreasing_line_color=config.dashboard.danger_color,
        ),
        row=1,
        col=1,
    )

    # Predictions overlay
    if "predictions" in predictions:
        pred_series = predictions["predictions"]
        fig.add_trace(
            go.Scatter(
                x=pred_series.index,
                y=pred_series,
                name="Predicted",
                line=dict(color=config.dashboard.primary_color, width=2, dash="dash"),
            ),
            row=1,
            col=1,
        )

        # Confidence intervals
        if "lower_bound" in predictions and "upper_bound" in predictions:
            fig.add_trace(
                go.Scatter(
                    x=predictions["upper_bound"].index,
                    y=predictions["upper_bound"],
                    name="Upper CI",
                    line=dict(width=0),
                    showlegend=False,
                ),
                row=1,
                col=1,
            )
            fig.add_trace(
                go.Scatter(
                    x=predictions["lower_bound"].index,
                    y=predictions["lower_bound"],
                    name="Confidence Interval",
                    fill="tonexty",
                    fillcolor=f"rgba(32, 190, 255, 0.2)",
                    line=dict(width=0),
                ),
                row=1,
                col=1,
            )

    # Volume bars
    colors = [
        (
            config.dashboard.success_color
            if row["close"] >= row["open"]
            else config.dashboard.danger_color
        )
        for _, row in raw_data.iterrows()
    ]
    fig.add_trace(
        go.Bar(
            x=raw_data.index,
            y=raw_data["volume"],
            name="Volume",
            marker_color=colors,
            showlegend=False,
        ),
        row=2,
        col=1,
    )

    # Layout
    fig.update_layout(
        height=config.dashboard.chart_height,
        xaxis_rangeslider_visible=False,
        template="plotly_dark",
        hovermode="x unified",
        paper_bgcolor=config.dashboard.background_dark,
        plot_bgcolor=config.dashboard.surface_dark,
    )

    st.plotly_chart(fig, use_container_width=True)


def render_advanced_metrics(features_df: pd.DataFrame, symbol: str):
    """
    Render advanced metrics from Critical Fixes (Phase 2 Integration).
    Shows Walk-Forward CV, Direct Forecasting, and Drift Detection.
    """
    import numpy as np

    st.divider()
    st.subheader("🎯 Advanced Analytics (M5 Kaggle Methods)")

    # Prepare features for models
    if "Close" not in features_df.columns and "close" in features_df.columns:
        features_df["Close"] = features_df["close"]

    # Check if we have enough data
    if len(features_df) < 100:
        st.warning(
            "⚠️  Need at least 100 samples for advanced analytics. Current: "
            + str(len(features_df))
        )
        return

    try:
        # Initialize session state for caching
        if "advanced_models" not in st.session_state:
            st.session_state.advanced_models = {}

        cache_key = f"{symbol}_models"

        # Train models if not cached or if user requests retrain
        col1, col2 = st.columns([3, 1])
        with col2:
            retrain = st.button("🔄 Retrain Models", key=f"retrain_{symbol}")

        if cache_key not in st.session_state.advanced_models or retrain:
            with st.spinner(f"Training advanced models for {symbol}..."):
                try:
                    results = train_with_all_fixes(
                        df_features=features_df,
                        target_col="Close",
                        test_size=28,
                        n_splits=3,  # Faster for dashboard
                    )
                    st.session_state.advanced_models[cache_key] = results
                    if retrain:
                        st.success("✅ Models retrained successfully!")
                except Exception as e:
                    st.error(f"Failed to train models: {e}")
                    logger.error(
                        f"Advanced metrics training failed: {e}", exc_info=True
                    )
                    return

        results = st.session_state.advanced_models.get(cache_key)
        if not results:
            return

        # 1. Walk-Forward CV Metrics (Fix #2)
        with st.expander(
            "🔍 Model Validation Metrics (Walk-Forward CV)", expanded=True
        ):
            cv_results = results["cv_results"]

            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric(
                    "MAE",
                    f"{cv_results['mae_mean']:.4f}",
                    help="Mean Absolute Error from walk-forward validation",
                )
            with col2:
                st.metric(
                    "RMSE",
                    f"{cv_results['rmse_mean']:.4f}",
                    help="Root Mean Squared Error",
                )
            with col3:
                st.metric(
                    "R²",
                    f"{cv_results['r2_mean']:.4f}",
                    help="Coefficient of determination",
                )
            with col4:
                st.metric(
                    "Directional Accuracy",
                    f"{cv_results.get('directional_accuracy_mean', 0):.1%}",
                    help="% of correctly predicted price direction",
                )

            st.caption("✅ Walk-Forward CV prevents data leakage (Fix #2)")
            st.caption("✅ LightGBM with linear_tree=True enabled (Fix #1)")

        # 2. Multi-Horizon Forecast (Fix #5)
        with st.expander("📊 Multi-Horizon Forecast (Direct Method)", expanded=False):
            forecaster = results["direct_forecaster"]

            # Get latest features
            X_latest = features_df.drop("Close", axis=1, errors="ignore").iloc[-1:]

            # Predict all horizons
            try:
                horizons_df = forecaster.predict_dataframe(X_latest)

                # Convert predictions to dict for visualization
                predictions_dict = {}
                for col in horizons_df.columns:
                    horizon = int(col.replace("t+", ""))
                    predictions_dict[horizon] = float(horizons_df[col].iloc[0])

                st.write("**Predictions for next 28 days:**")

                # Show key horizons with styled cards
                key_horizons = [1, 7, 14, 28]
                if all(h in predictions_dict for h in key_horizons):
                    key_preds = {h: predictions_dict[h] for h in key_horizons}
                    st.markdown(
                        create_prediction_cards(key_preds), unsafe_allow_html=True
                    )

                st.divider()

                # Interactive forecast chart
                st.markdown("### 📈 Forecast Visualization")

                # Prepare OHLC data for chart
                historical_ohlc = features_df.copy()
                if "open" not in historical_ohlc.columns:
                    # Create synthetic OHLC if not available
                    historical_ohlc["open"] = historical_ohlc["Close"]
                    historical_ohlc["high"] = historical_ohlc["Close"] * 1.01
                    historical_ohlc["low"] = historical_ohlc["Close"] * 0.99
                    historical_ohlc["close"] = historical_ohlc["Close"]

                current_price = float(features_df["Close"].iloc[-1])

                # Create and display chart
                fig = create_forecast_chart(
                    historical_data=historical_ohlc.tail(60),  # Last 60 days
                    predictions=predictions_dict,
                    current_price=current_price,
                    symbol=symbol,
                )

                st.plotly_chart(fig, use_container_width=True)

                st.divider()

                # Full forecast table
                st.markdown("### 📋 Complete Forecast Table")
                pred_table = create_prediction_table(predictions_dict)
                st.dataframe(pred_table, use_container_width=True, hide_index=True)

                st.caption("✅ Direct forecasting: No error accumulation (Fix #5)")
                st.caption(
                    f"✅ {len(forecaster.models)} horizon-specific models trained"
                )

            except Exception as e:
                st.error(f"Forecast generation failed: {e}")
                logger.error(f"Direct forecasting failed: {e}", exc_info=True)

        # 3. Data Drift Detection (Fix #3)
        with st.expander("⚠️ Data Drift Detection", expanded=False):
            drift_detector = results["drift_detector"]

            # Check drift on recent data vs training data
            X_features = features_df.drop("Close", axis=1, errors="ignore")

            # Use last 30% as "current" data for drift check
            split_idx = int(len(X_features) * 0.7)
            X_current = X_features.iloc[split_idx:]

            try:
                drift_results = drift_detector.detect_data_drift(
                    X_current, target_column="Close"
                )

                if drift_results["dataset_drift"]:
                    st.warning(
                        f"⚠️  **Drift detected** in {drift_results['n_drifted_features']} "
                        f"out of {drift_results['n_features']} features ({drift_results['n_drifted_features']/drift_results['n_features']*100:.1f}%)"
                    )
                    st.caption("💡 Consider retraining the model with recent data")
                else:
                    st.success("✅ **No drift detected** - Model is still valid")

                # Show drift details
                col1, col2 = st.columns(2)
                with col1:
                    st.metric("Drifted Features", drift_results["n_drifted_features"])
                with col2:
                    st.metric("Total Features", drift_results["n_features"])

                # Link to detailed report
                if drift_results["report_path"]:
                    st.info(f"📄 Detailed report: `{drift_results['report_path']}`")

                st.caption("✅ Kolmogorov-Smirnov test for drift detection (Fix #3)")

            except Exception as e:
                st.error(f"Drift detection failed: {e}")
                logger.error(f"Drift detection failed: {e}", exc_info=True)

    except Exception as e:
        st.error(f"Advanced analytics failed: {e}")
        logger.error(f"render_advanced_metrics error: {e}", exc_info=True)


def render_metrics(symbol: str, data: dict):
    """Render key metrics."""
    if data is None:
        return

    col1, col2, col3, col4 = st.columns(4)

    # Latest price
    latest_price = data.get("latest_price")
    with col1:
        st.metric("Latest Price", f"${latest_price:.2f}" if latest_price else "N/A")

    # Next prediction
    next_pred = data.get("next_prediction", {})
    predicted_price = next_pred.get("price")
    with col2:
        delta = (
            predicted_price - latest_price
            if (predicted_price and latest_price)
            else None
        )
        st.metric(
            "Predicted Price",
            f"${predicted_price:.2f}" if predicted_price else "N/A",
            delta=f"{delta:+.2f}" if delta else None,
        )

    # Confidence
    confidence = next_pred.get("confidence")
    with col3:
        st.metric("Confidence", f"{confidence*100:.1f}%" if confidence else "N/A")

    # Performance metrics
    metrics = data.get("metrics", {})
    r2 = metrics.get("r2")
    with col4:
        st.metric("Model R²", f"{r2:.3f}" if r2 is not None else "N/A")


def render_comparison_table(api_handler: APIHandler, symbols: list):
    """Render comparison matrix."""
    st.subheader("📊 Symbol Comparison")

    with st.spinner("Generating comparison matrix..."):
        comparison_df = api_handler.get_comparison_matrix(symbols)

    if comparison_df is not None and not comparison_df.empty:
        # Format DataFrame
        styled_df = comparison_df.style.format(
            {
                "Latest Price": "${:.2f}",
                "Predicted Price": "${:.2f}",
                "Confidence": "{:.1%}",
                "MAE": "{:.2f}",
                "RMSE": "{:.2f}",
                "R²": "{:.3f}",
            }
        )
        st.dataframe(styled_df, use_container_width=True)
    else:
        st.warning("No comparison data available")


def main():
    """Main application entry point."""
    # Render UI components
    render_header()
    controls = render_sidebar()

    # Page routing
    if controls["page"] == "Ultimate Analysis":
        # Import and run ultimate analysis page
        try:
            import sys
            import importlib.util

            # Load the ultimate analysis module
            spec = importlib.util.spec_from_file_location(
                "ultimate_analysis",
                "kaggle_inspired_dashboard/pages/ultimate_analysis.py",
            )
            if spec and spec.loader:
                ultimate_module = importlib.util.module_from_spec(spec)
                sys.modules["ultimate_analysis"] = ultimate_module
                spec.loader.exec_module(ultimate_module)
                # The module will execute its Streamlit code directly
                return
        except Exception as e:
            st.error(f"Failed to load Ultimate Analysis page: {e}")
            logger.error(f"Ultimate Analysis page error: {e}", exc_info=True)
            return

    # Quick single symbol analysis mode (simplified Kaggle-style panel)
    if controls["view_mode"] == "Single Symbol Quick Analysis":
        col_a, col_b, col_c = st.columns([3, 1, 1])
        with col_a:
            single_symbol = (
                st.text_input(
                    "Symbol",
                    value=controls["symbols"][0] if controls["symbols"] else "AAPL",
                )
                .strip()
                .upper()
            )
        with col_b:
            timeframe = st.selectbox(
                "Timeframe",
                ["1d", "4h", "1h"],
                index=["1d", "4h", "1h"].index(controls["timeframe"]),
            )
        with col_c:
            lookback_days = st.number_input(
                "Lookback Days",
                min_value=30,
                max_value=720,
                value=controls["lookback_days"],
                step=30,
            )

        if st.button("⚡ Run Quick Analysis", type="primary", use_container_width=True):
            with st.spinner("Loading data & generating predictions..."):
                logger.info(f"Starting analysis for {single_symbol} ({timeframe})")

                # Optional REST API path
                if controls.get("use_api"):
                    import requests

                    try:
                        logger.info(f"Using REST API for predictions: {single_symbol}")
                        payload = {
                            "symbol": single_symbol,
                            "timeframe": timeframe,
                            "lookback_days": int(lookback_days),
                            "advanced": True,
                        }
                        resp = requests.post(
                            f"{controls['api_base'].rstrip('/')}/predict",
                            json=payload,
                            timeout=30,
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        idx = pd.to_datetime(data.get("index", []))
                        pred_series = pd.Series(data.get("predictions", []), index=idx)
                        logger.info(
                            f"API predictions generated: {len(pred_series)} points"
                        )

                        # Fetch raw OHLC for chart
                        ds, _ = get_services()
                        raw_df = ds.fetch_market_data(
                            single_symbol, timeframe, lookback_days
                        )
                        if raw_df is None or raw_df.empty:
                            st.error("No raw data available for chart.")
                            st.stop()

                        display_df = raw_df.copy()
                        for src, dst in [
                            ("open", "Open"),
                            ("high", "High"),
                            ("low", "Low"),
                            ("close", "Close"),
                        ]:
                            if (
                                src in display_df.columns
                                and dst not in display_df.columns
                            ):
                                display_df[dst] = display_df[src]

                        chart = create_candlestick_with_predictions(
                            display_df[["Open", "High", "Low", "Close"]].tail(400),
                            pred_series.tail(400),
                        )
                        st.plotly_chart(chart, use_container_width=True)

                        # Metrics
                        st.subheader("Key Metrics")
                        latest_price = display_df["Close"].iloc[-1]
                        predicted_price = (
                            float(pred_series.iloc[-1]) if len(pred_series) else None
                        )
                        m1, m2 = st.columns(2)
                        with m1:
                            st.metric("Latest Price", f"${latest_price:.2f}")
                        with m2:
                            st.metric(
                                "Predicted",
                                f"${predicted_price:.2f}" if predicted_price else "N/A",
                            )
                        st.success("Predictions served via REST API")
                        return
                    except Exception as e:
                        logger.error(
                            f"REST API call failed for {single_symbol}: {e}",
                            exc_info=True,
                        )
                        st.error(
                            f"REST API call failed: {e}. Falling back to local model."
                        )

                # Local model fallback
                try:
                    logger.info(f"Using local model for {single_symbol}")
                    features_df = load_features(single_symbol, timeframe, lookback_days)
                    if features_df is None or features_df.empty:
                        logger.warning(f"No features generated for {single_symbol}")
                        st.error("No data/features generated for the selected symbol.")
                        st.stop()

                    _, ms = get_services()
                    preds = ms.predict(features_df, symbol=single_symbol)
                    if preds is None:
                        logger.error(f"Model prediction failed for {single_symbol}")
                        st.error(
                            "Model failed to generate predictions. Check logs for details."
                        )
                        st.stop()

                    logger.info(
                        f"Predictions generated for {single_symbol}: {len(preds)} points"
                    )
                except Exception as e:
                    logger.error(
                        f"Local model failed for {single_symbol}: {e}", exc_info=True
                    )
                    st.error(f"Analysis failed: {e}")
                    st.stop()

                display_df = features_df.copy()
                for src, dst in [
                    ("open", "Open"),
                    ("high", "High"),
                    ("low", "Low"),
                    ("close", "Close"),
                ]:
                    if src in display_df.columns and dst not in display_df.columns:
                        display_df[dst] = display_df[src]

                chart = create_candlestick_with_predictions(
                    display_df[["Open", "High", "Low", "Close"]].tail(400),
                    preds["predictions"].tail(400),
                )
                st.plotly_chart(chart, use_container_width=True)

                st.subheader("Key Metrics")
                latest_price = (
                    features_df["close"].iloc[-1]
                    if "close" in features_df.columns
                    else None
                )
                predicted_price = preds["predictions"].iloc[-1]
                lower = preds["lower_bound"].iloc[-1]
                upper = preds["upper_bound"].iloc[-1]
                conf = preds.get("confidence", pd.Series([None])).iloc[-1]
                m1, m2, m3, m4 = st.columns(4)
                with m1:
                    st.metric(
                        "Latest Price",
                        f"${latest_price:.2f}" if latest_price else "N/A",
                    )
                with m2:
                    st.metric("Predicted", f"${predicted_price:.2f}")
                with m3:
                    st.metric("Range", f"${lower:.2f} – ${upper:.2f}")
                with m4:
                    st.metric(
                        "Confidence", f"{conf*100:.1f}%" if conf is not None else "N/A"
                    )

                with st.expander("Raw Feature Snapshot"):
                    st.dataframe(features_df.tail(25))

                # Phase 2: Advanced Metrics from Critical Fixes
                if CRITICAL_FIXES_AVAILABLE:
                    render_advanced_metrics(features_df, single_symbol)

        st.info(
            "Switch to 'Multi-Symbol Analysis' in the sidebar for batch evaluation."
        )
        return

    # Get API handler
    api_handler = get_api_handler()

    # Handle actions
    if controls["clear_cache"]:
        api_handler.clear_cache()
        st.sidebar.success("✅ Cache cleared!")
        st.rerun()

    if not controls["analyze"] and "analysis_results" not in st.session_state:
        st.info("👈 Configure symbols and click **Analyze** to start")
        return

    # Analyze symbols
    if controls["analyze"]:
        with st.spinner("🔄 Analyzing symbols..."):
            results = api_handler.get_batch_analysis(
                controls["symbols"],
                timeframe=controls["timeframe"],
                lookback_days=controls["lookback_days"],
            )
            st.session_state.analysis_results = results
            st.session_state.controls = controls

    # Display results
    if "analysis_results" in st.session_state:
        results = st.session_state.analysis_results
        controls = st.session_state.controls

        # Individual symbol analysis
        for symbol in controls["symbols"]:
            st.subheader(f"📈 {symbol}")
            data = results.get(symbol)

            if data is not None:
                render_metrics(symbol, data)
                render_price_chart(symbol, data)

                # Expandable details
                with st.expander(f"🔍 Detailed Metrics - {symbol}"):
                    metrics = data.get("metrics", {})
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("MAE", f"{metrics.get('mae', 0):.2f}")
                    with col2:
                        st.metric("RMSE", f"{metrics.get('rmse', 0):.2f}")
                    with col3:
                        st.metric("Samples", metrics.get("n_samples", 0))
            else:
                st.error(f"❌ Analysis failed for {symbol}")

            st.divider()

        # Comparison table
        if len(controls["symbols"]) > 1:
            render_comparison_table(api_handler, controls["symbols"])


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        logger.exception("Dashboard error: %s", e)
        st.error(f"❌ An error occurred: {e}")
        st.info("Check logs for details")
