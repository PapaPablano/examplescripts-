"""
pages/trading_page.py - LIVE TRADING DASHBOARD
"""

import logging
import plotly.graph_objects as go
import streamlit as st
import pandas as pd
from main_production_system.dashboard.core.data_pipeline import (
    get_data_and_features,
)
from main_production_system.dashboard.core.model_manager import (
    predict_signal,
    get_model_status,
    format_prediction_result,
    get_ensemble_breakdown,
    format_ensemble_display,
    load_kaggle_prophet_ensemble,
)
import numpy as np
from components.chart_builder import (
    build_price_chart,
)
from components.indicator_overlays import (
    add_simple_moving_average,
)


logger = logging.getLogger(__name__)


def render():
    """
    Live Trading Dashboard Page
    - Real-time price display
    - Latest ML signal (BUY/SELL/HOLD)
    - Interactive chart with technical overlays
    - Signal details
    """

    st.set_page_config(page_title="📊 Trading Dashboard", layout="wide")

    # ===== GET SESSION DATA =====
    symbol = st.session_state.get("symbol", "AAPL")
    timeframe = st.session_state.get("timeframe", "1d")
    days = st.session_state.get("days", 30)
    models = st.session_state.get("models", {})

    model_status = get_model_status(models)

    # ===== PAGE HEADER =====
    st.title("📊 Live Trading Dashboard")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Symbol", symbol)
    with col2:
        st.metric("Timeframe", timeframe)
    with col3:
        st.metric("History", f"{days}d")
    with col4:
        color = "🟢" if model_status["inference_available"] else "🔴"
        st.metric("Status", f"{color} {model_status['message']}")

    st.divider()

    # ===== LOAD DATA =====
    try:
        logger.info(f"[TRADING] Loading {symbol} data…")
        df_raw, df_features = get_data_and_features(symbol, timeframe, days)

        # ===== SECTION 1: LATEST SIGNAL =====
        st.subheader("🎯 Latest Signal")

        with st.spinner("Generating prediction…"):
            pred = predict_signal(df_features, models)
            formatted = format_prediction_result(pred)

        col1, col2, col3 = st.columns(3)
        with col1:
            action_color = {"BUY": "🟢", "SELL": "🔴", "HOLD": "🟡"}
            st.markdown(
                (
                    f"<h2 style='text-align: center; color: {_action_to_color(formatted['action'])}'>"
                    f"{action_color.get(formatted['action'], '❓')} {formatted['action']}"
                    f"</h2>"
                ),
                unsafe_allow_html=True,
            )
        with col2:
            st.metric("Confidence", formatted["confidence"])
        with col3:
            st.caption(f"Model: {pred['model_used']}")
            st.caption(f"Time: {formatted['timestamp']}")

        st.divider()

        # ===== SECTION 1.5: ENSEMBLE BREAKDOWN (Kaggle-Prophet Hybrid) =====
        kaggle_model = models.get('kaggle_prophet')
        if kaggle_model is not None and hasattr(kaggle_model, 'predict'):
            try:
                st.subheader("🎛️ Ensemble Component Breakdown")
                
                # Get individual component predictions
                component_preds = kaggle_model.get_component_predictions(
                    df_features, 
                    df_ohlcv_test=df_raw
                )
                
                breakdown = get_ensemble_breakdown(pred, models)
                
                # Display component metrics with actual prediction values
                col1, col2, col3, col4 = st.columns(4)
                
                with col1:
                    transformer_pred = component_preds.get('transformer', np.array([0]))
                    transformer_mean = float(np.mean(transformer_pred))
                    transformer_info = breakdown.get('components', {}).get('transformer', {})
                    available = transformer_info.get('available', False)
                    status = "✓" if available else "✗"
                    st.metric(
                        "Transformer",
                        f"{transformer_mean:.2f}",
                        delta=status,
                        delta_color="normal" if available else "off"
                    )
                
                with col2:
                    xgb_refined = component_preds.get('xgb_refined', np.array([0]))
                    xgb_mean = float(np.mean(xgb_refined))
                    xgb_info = breakdown.get('components', {}).get('xgboost', {})
                    bilstm_info = breakdown.get('components', {}).get('bilstm', {})
                    both_available = xgb_info.get('available', False) and bilstm_info.get('available', False)
                    status = "✓" if both_available else "⚠️"
                    st.metric(
                        "BiLSTM + XGBoost",
                        f"{xgb_mean:.2f}",
                        delta=status,
                        delta_color="normal" if both_available else "off"
                    )
                
                with col3:
                    prophet_signal = component_preds.get('prophet', np.array([0]))
                    prophet_mean = float(np.mean(prophet_signal))
                    prophet_info = breakdown.get('components', {}).get('prophet', {})
                    prophet_available = prophet_info.get('available', False)
                    status = "✓" if prophet_available else "✗"
                    st.metric(
                        "Prophet Trend",
                        f"{prophet_mean:.2f}",
                        delta=status,
                        delta_color="normal" if prophet_available else "off"
                    )
                
                with col4:
                    ensemble_pred = component_preds.get('ensemble', np.array([0]))
                    ensemble_mean = float(np.mean(ensemble_pred))
                    st.metric(
                        "Ensemble Signal",
                        f"{ensemble_mean:.2f}",
                        delta=f"{formatted['action']}",
                        delta_color="normal" if formatted['action'] != 'HOLD' else "off"
                    )
                
                # Display Prophet-specific details if available
                if 'prophet_info' in breakdown and breakdown['prophet_info'].get('available'):
                    st.info(
                        f"📊 Prophet: {breakdown['prophet_info']['regressor_count']} regressors, "
                        f"Custom Holidays: {'Yes' if breakdown['prophet_info']['has_custom_holidays'] else 'No'}, "
                        f"Uncertainty Intervals: {'Enabled' if breakdown['prophet_info']['uncertainty_intervals_enabled'] else 'Disabled'}"
                    )
                
                st.divider()
            except Exception as e:
                logger.warning(f"[TRADING] Ensemble breakdown failed: {e}")
                # Continue without breakdown display

        # ===== SECTION 2: PRICE & INDICATORS CHART =====
        st.subheader("📈 Price with 20-Day SMA")
        # Build chart
        fig = build_price_chart(df_raw, title=f"{symbol} - {timeframe}")

        # Calculate and add SMA overlay
        try:
            sma_series = add_simple_moving_average(df_raw, window=20)
            fig.add_trace(
                go.Scatter(
                    x=df_raw['Date'],
                    y=sma_series,
                    mode='lines',
                    name='SMA(20)',
                    line=dict(color='orange', width=2),
                    yaxis='y',
                )
            )
            logger.info(f"[TRADING] SMA overlay added")
        except Exception as e:
            logger.warning(f"[TRADING] SMA overlay failed: {e}")
            st.info("⚠️ SMA overlay unavailable (chart data only)")

        st.plotly_chart(fig, use_container_width=True)

        # ===== SECTION 2.5: PROPHET FORECAST PLOT =====
        kaggle_model = models.get('kaggle_prophet')
        if kaggle_model is not None and hasattr(kaggle_model, 'prophet_model') and kaggle_model.prophet_model is not None:
            try:
                st.subheader("📊 Prophet Forecast Visualization")
                
                # Get Prophet forecast
                prophet_model = kaggle_model.prophet_model
                
                # Create future dataframe for visualization
                # Use last 30 days + next 30 days forecast
                future = prophet_model.make_future_dataframe(periods=30, include_history=True)
                forecast = prophet_model.predict(future)
                
                # Create Plotly figure for Prophet forecast
                fig_prophet = go.Figure()
                
                # Historical data
                if len(prophet_model.history) > 0:
                    fig_prophet.add_trace(go.Scatter(
                        x=prophet_model.history['ds'],
                        y=prophet_model.history['y'],
                        mode='lines',
                        name='Historical',
                        line=dict(color='blue', width=2)
                    ))
                
                # Forecast
                if len(forecast) > 0:
                    fig_prophet.add_trace(go.Scatter(
                        x=forecast['ds'],
                        y=forecast['yhat'],
                        mode='lines',
                        name='Forecast',
                        line=dict(color='green', width=2, dash='dash')
                    ))
                    
                    # Uncertainty intervals if available
                    if 'yhat_lower' in forecast.columns and 'yhat_upper' in forecast.columns:
                        fig_prophet.add_trace(go.Scatter(
                            x=forecast['ds'],
                            y=forecast['yhat_upper'],
                            mode='lines',
                            name='Upper Bound',
                            line=dict(width=0),
                            showlegend=False
                        ))
                        fig_prophet.add_trace(go.Scatter(
                            x=forecast['ds'],
                            y=forecast['yhat_lower'],
                            mode='lines',
                            name='Lower Bound',
                            line=dict(width=0),
                            fillcolor='rgba(0,100,80,0.2)',
                            fill='tonexty',
                            showlegend=True
                        ))
                
                fig_prophet.update_layout(
                    title=f"Prophet Forecast for {symbol}",
                    xaxis_title="Date",
                    yaxis_title="Price",
                    hovermode='x unified',
                    height=400
                )
                
                st.plotly_chart(fig_prophet, use_container_width=True)
                logger.info("[TRADING] Prophet forecast plot added")
            except Exception as e:
                logger.warning(f"[TRADING] Prophet plot failed: {e}")
                st.info("⚠️ Prophet forecast visualization unavailable")

        st.divider()

        # ===== SECTION 3: RECENT DATA TABLE =====
        st.subheader("📋 Recent Candles")
        display_cols = ["Date", "Open", "High", "Low", "Close", "Volume"]
        display_cols = [c for c in display_cols if c in df_raw.columns]
        st.dataframe(
            df_raw[display_cols].tail(10).style.format(
                {
                    "Open": "${:.2f}",
                    "High": "${:.2f}",
                    "Low": "${:.2f}",
                    "Close": "${:.2f}",
                    "Volume": "{:,.0f}",
                }
            ),
            use_container_width=True,
        )

        # ===== SECTION 4: SIGNAL INTERPRETATION =====
        st.subheader("💡 Signal Interpretation")
        interpretation = {
            "BUY": "✅ Model predicts upward momentum. Consider entering long positions.",
            "SELL": "⚠️ Model predicts downward momentum. Consider exiting or going short.",
            "HOLD": "⏸️ Model shows mixed signals. Wait for clearer confirmation.",
        }
        st.info(interpretation.get(formatted["action"], "Unknown signal"))

        # ===== SECTION 5: MODEL INFO =====
        with st.expander("🔍 Model Details"):
            st.write(f"**Model Used**: {pred['model_used']}")
            st.write(f"**Confidence Score**: {formatted['confidence']}")
            st.write(
                f"**Raw Signal**: {formatted['signal_raw']} (-1=SELL, 0=HOLD, 1=BUY)"
            )
            st.write(f"**Timestamp**: {formatted['timestamp']}")
            st.write(f"**Status**: {formatted['status']}")
            if formatted["error_message"]:
                st.error(f"Error: {formatted['error_message']}")
            
            # Add ensemble breakdown details if available
            breakdown = get_ensemble_breakdown(pred, models)
            if breakdown.get('components'):
                st.markdown("---")
                st.markdown("### 🎛️ Ensemble Breakdown")
                st.markdown(format_ensemble_display(breakdown))

        logger.info("[TRADING] ✅ Page rendered successfully")

    except Exception as e:
        st.error(f"❌ Error rendering trading dashboard: {e}")
        logger.error(f"[TRADING] {e}", exc_info=True)


def _action_to_color(action: str) -> str:
    """Map action to HTML color."""
    color_map = {"BUY": "#00cc44", "SELL": "#ff0000", "HOLD": "#ffaa00"}
    return color_map.get(action, "#888888")


