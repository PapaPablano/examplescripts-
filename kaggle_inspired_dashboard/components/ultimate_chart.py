"""
Ultimate All-In-One Interactive Stock Chart
Combines: OHLC + Predictions + Seasonality + Trend + Technical Indicators
Blueprint Section 5: Result Visualization & Dashboard Design

Interactive Layers (Toggle On/Off):
- Historical OHLC candlesticks
- Multi-horizon predictions (t+1, t+7, t+14, t+28)
- Prophet forecast with confidence bands
- STL trend line
- STL seasonal component
- Technical indicators (SMA, EMA, Bollinger Bands)
- Volume profile
- Residual analysis overlay
"""

import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
from typing import Dict, Optional
from datetime import timedelta


def create_ultimate_chart(
    data: pd.DataFrame,
    symbol: str,
    direct_predictions: Optional[Dict[int, float]] = None,
    prophet_forecast: Optional[pd.DataFrame] = None,
    stl_components: Optional[Dict[str, pd.Series]] = None,
    residuals: Optional[np.ndarray] = None,
    show_volume: bool = True,
    show_technical: bool = True,
) -> go.Figure:
    """
    Create comprehensive all-in-one interactive chart

    Args:
        data: Historical OHLCV DataFrame
        symbol: Stock symbol
        direct_predictions: Dict of {horizon: price} from Direct Forecaster
        prophet_forecast: Prophet forecast DataFrame
        stl_components: Dict with 'trend', 'seasonal', 'residual'
        residuals: Model residuals for diagnostics
        show_volume: Include volume subplot
        show_technical: Include technical indicators

    Returns:
        Plotly figure with all components
    """

    # Calculate subplot layout
    if show_volume:
        rows = 2
        row_heights = [0.7, 0.3]
        specs = [[{"secondary_y": True}], [{}]]
    else:
        rows = 1
        row_heights = [1.0]
        specs = [[{"secondary_y": True}]]

    fig = make_subplots(
        rows=rows,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=row_heights,
        specs=specs,
        subplot_titles=(f"{symbol} - Ultimate Analysis" if not show_volume else None,),
    )

    # ============================================
    # LAYER 1: OHLC CANDLESTICKS (Base Layer)
    # ============================================
    fig.add_trace(
        go.Candlestick(
            x=data.index,
            open=data["open"],
            high=data["high"],
            low=data["low"],
            close=data["close"],
            name="OHLC",
            increasing_line_color="#26a69a",
            decreasing_line_color="#ef5350",
            showlegend=True,
            legendgroup="price",
        ),
        row=1,
        col=1,
    )

    # ============================================
    # LAYER 2: STL TREND LINE
    # ============================================
    if stl_components and "trend" in stl_components:
        trend = stl_components["trend"]
        fig.add_trace(
            go.Scatter(
                x=trend.index,
                y=trend.values,
                mode="lines",
                name="STL Trend",
                line=dict(color="#FFA726", width=3, dash="dash"),
                visible="legendonly",  # Hidden by default, toggle on
                legendgroup="analysis",
            ),
            row=1,
            col=1,
        )

    # ============================================
    # LAYER 3: TECHNICAL INDICATORS
    # ============================================
    if show_technical:
        # Calculate SMAs
        sma_20 = data["close"].rolling(20).mean()
        sma_50 = data["close"].rolling(50).mean()

        fig.add_trace(
            go.Scatter(
                x=data.index,
                y=sma_20,
                mode="lines",
                name="SMA(20)",
                line=dict(color="#42A5F5", width=1.5),
                visible="legendonly",
                legendgroup="technical",
            ),
            row=1,
            col=1,
        )

        fig.add_trace(
            go.Scatter(
                x=data.index,
                y=sma_50,
                mode="lines",
                name="SMA(50)",
                line=dict(color="#AB47BC", width=1.5),
                visible="legendonly",
                legendgroup="technical",
            ),
            row=1,
            col=1,
        )

        # Bollinger Bands
        bb_middle = data["close"].rolling(20).mean()
        bb_std = data["close"].rolling(20).std()
        bb_upper = bb_middle + (2 * bb_std)
        bb_lower = bb_middle - (2 * bb_std)

        fig.add_trace(
            go.Scatter(
                x=data.index,
                y=bb_upper,
                mode="lines",
                name="BB Upper",
                line=dict(color="rgba(100,100,100,0.3)", width=1),
                showlegend=False,
                visible="legendonly",
                legendgroup="technical",
            ),
            row=1,
            col=1,
        )

        fig.add_trace(
            go.Scatter(
                x=data.index,
                y=bb_lower,
                mode="lines",
                name="BB Lower",
                line=dict(color="rgba(100,100,100,0.3)", width=1),
                fill="tonexty",
                fillcolor="rgba(100,100,100,0.1)",
                showlegend=True,
                visible="legendonly",
                legendgroup="technical",
            ),
            row=1,
            col=1,
        )

    # ============================================
    # LAYER 4: DIRECT MULTI-HORIZON PREDICTIONS
    # ============================================
    if direct_predictions:
        last_date = data.index[-1]
        current_price = data["close"].iloc[-1]

        pred_dates = [last_date]
        pred_prices = [current_price]

        for horizon in sorted(direct_predictions.keys()):
            future_date = last_date + timedelta(days=horizon)
            pred_dates.append(future_date)
            pred_prices.append(direct_predictions[horizon])

        fig.add_trace(
            go.Scatter(
                x=pred_dates,
                y=pred_prices,
                mode="lines+markers",
                name="Direct Forecast",
                line=dict(color="#2196F3", width=4),
                marker=dict(size=10, color="#2196F3", symbol="diamond"),
                legendgroup="predictions",
            ),
            row=1,
            col=1,
        )

        # Add annotations for key horizons
        for horizon, price in direct_predictions.items():
            if horizon in [1, 7, 14, 28]:  # Key horizons only
                fig.add_annotation(
                    x=last_date + timedelta(days=horizon),
                    y=price,
                    text=f"t+{horizon}: ${price:.2f}",
                    showarrow=True,
                    arrowhead=2,
                    arrowcolor="#2196F3",
                    bgcolor="rgba(33, 150, 243, 0.8)",
                    font=dict(color="white", size=11),
                    ax=0,
                    ay=-40,
                )

    # ============================================
    # LAYER 5: PROPHET FORECAST WITH CONFIDENCE
    # ============================================
    if prophet_forecast is not None:
        # Future predictions only (after historical data)
        # FIX: Convert both to timezone-naive for comparison
        last_date = pd.Timestamp(data.index[-1])
        if hasattr(last_date, 'tz') and last_date.tz is not None:
            last_date = last_date.tz_localize(None)
        
        prophet_ds = pd.to_datetime(prophet_forecast["ds"])
        if hasattr(prophet_ds.dt, 'tz') and prophet_ds.dt.tz is not None:
            prophet_ds = prophet_ds.dt.tz_localize(None)
        
        future_mask = prophet_ds > last_date
        future_forecast = prophet_forecast[future_mask]

        # Upper confidence band
        fig.add_trace(
            go.Scatter(
                x=future_forecast["ds"],
                y=future_forecast["yhat_upper"],
                mode="lines",
                name="Prophet 95% Upper",
                line=dict(color="rgba(156, 39, 176, 0)", width=0),
                showlegend=False,
                visible="legendonly",
                legendgroup="prophet",
            ),
            row=1,
            col=1,
        )

        # Prediction line with confidence band fill
        fig.add_trace(
            go.Scatter(
                x=future_forecast["ds"],
                y=future_forecast["yhat"],
                mode="lines",
                name="Prophet Forecast",
                line=dict(color="#9C27B0", width=3, dash="dot"),
                visible="legendonly",
                legendgroup="prophet",
            ),
            row=1,
            col=1,
        )

        # Lower confidence band
        fig.add_trace(
            go.Scatter(
                x=future_forecast["ds"],
                y=future_forecast["yhat_lower"],
                mode="lines",
                name="Prophet 95% Lower",
                line=dict(color="rgba(156, 39, 176, 0)", width=0),
                fill="tonexty",
                fillcolor="rgba(156, 39, 176, 0.2)",
                showlegend=True,
                visible="legendonly",
                legendgroup="prophet",
            ),
            row=1,
            col=1,
        )

    # ============================================
    # LAYER 6: STL SEASONAL COMPONENT (Secondary Y-axis)
    # ============================================
    if stl_components and "seasonal" in stl_components:
        seasonal = stl_components["seasonal"]
        fig.add_trace(
            go.Scatter(
                x=seasonal.index,
                y=seasonal.values,
                mode="lines",
                name="Seasonal Component",
                line=dict(color="#4CAF50", width=2),
                yaxis="y2",
                visible="legendonly",
                legendgroup="analysis",
            ),
            row=1,
            col=1,
            secondary_y=True,
        )

    # ============================================
    # LAYER 7: VOLUME BARS (Bottom Subplot)
    # ============================================
    if show_volume:
        colors = [
            "#26a69a" if data["close"].iloc[i] >= data["open"].iloc[i] else "#ef5350"
            for i in range(len(data))
        ]

        fig.add_trace(
            go.Bar(
                x=data.index,
                y=data["volume"],
                name="Volume",
                marker_color=colors,
                showlegend=True,
                legendgroup="volume",
            ),
            row=2,
            col=1,
        )

    # ============================================
    # LAYOUT & STYLING
    # ============================================
    fig.update_layout(
        title=dict(
            text=f"<b>{symbol}</b> - Comprehensive Analysis Dashboard<br>"
            + "<sub>Toggle layers in legend | Hover for details | Drag to zoom</sub>",
            x=0.5,
            xanchor="center",
            font=dict(size=24, color="white"),
        ),
        xaxis_title="Date",
        yaxis_title="Price ($)",
        template="plotly_dark",
        hovermode="x unified",
        height=900 if show_volume else 700,
        showlegend=True,
        legend=dict(
            orientation="v",
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01,
            bgcolor="rgba(0,0,0,0.8)",
            bordercolor="white",
            borderwidth=1,
            font=dict(size=11),
            groupclick="toggleitem",  # Click to toggle individual items
        ),
        xaxis=dict(
            rangeslider=dict(visible=False),
            rangeselector=dict(
                buttons=list(
                    [
                        dict(count=7, label="1w", step="day", stepmode="backward"),
                        dict(count=1, label="1m", step="month", stepmode="backward"),
                        dict(count=3, label="3m", step="month", stepmode="backward"),
                        dict(count=6, label="6m", step="month", stepmode="backward"),
                        dict(count=1, label="1y", step="year", stepmode="backward"),
                        dict(step="all", label="All"),
                    ]
                ),
                bgcolor="rgba(0,0,0,0.5)",
                activecolor="#2196F3",
                font=dict(color="white"),
            ),
        ),
        dragmode="zoom",
        modebar=dict(bgcolor="rgba(0,0,0,0.5)", color="white", activecolor="#2196F3"),
    )

    # Update secondary y-axis for seasonal component
    fig.update_yaxes(
        title_text="Seasonal Component", secondary_y=True, row=1, col=1, showgrid=False
    )

    if show_volume:
        fig.update_yaxes(title_text="Volume", row=2, col=1)

    return fig


# Helper function to prepare all data for the chart
def prepare_chart_data(symbol: str, days: int = 365) -> Dict:
    """
    Fetch and prepare all data needed for ultimate chart

    Returns:
        Dict with all components ready for plotting
    """
    from kaggle_inspired_dashboard.data.data_service import DataService
    from kaggle_inspired_dashboard.data.advanced_feature_pipeline import (
        engineer_all_features,
    )
    from kaggle_inspired_dashboard.models.direct_forecaster import DirectForecaster
    from kaggle_inspired_dashboard.models.prophet_model import ProphetModel
    from kaggle_inspired_dashboard.data.stl_decomposition import stl_decompose
    import logging

    logger = logging.getLogger(__name__)
    logger.info(f"Preparing ultimate chart data for {symbol}...")

    # 1. Fetch market data
    ds = DataService()
    data = ds.fetch_market_data(symbol, lookback_days=days)

    if data is None or data.empty:
        raise ValueError(f"Failed to fetch market data for {symbol}")

    # 2. Engineer features
    data_with_features = engineer_all_features(data)

    # 3. Prepare for modeling
    feature_cols = [
        col
        for col in data_with_features.columns
        if col not in ["open", "high", "low", "close", "volume"]
    ]
    X = data_with_features[feature_cols].fillna(0)
    y = data_with_features["close"]

    # 4. Train Direct Forecaster
    forecaster = DirectForecaster(horizons=[1, 3, 7, 14, 21, 28])
    forecaster.train(X, y, n_jobs=-1)
    predictions_dict = forecaster.predict(X.iloc[-1:])
    predictions_dict = {h: float(p[0]) for h, p in predictions_dict.items()}

    # 5. Train Prophet
    prophet = ProphetModel()
    prophet.train(data, target_col="close")
    prophet_forecast = prophet.predict(periods=28)

    # 6. STL Decomposition
    trend, seasonal, residual = stl_decompose(data["close"], seasonal=13)
    stl_components = {"trend": trend, "seasonal": seasonal, "residual": residual}

    logger.info("✓ All chart data prepared")

    return {
        "data": data,
        "symbol": symbol,
        "direct_predictions": predictions_dict,
        "prophet_forecast": prophet_forecast,
        "stl_components": stl_components,
        "features": X,
        "target": y,
    }
