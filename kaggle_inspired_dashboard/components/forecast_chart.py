"""
Multi-Horizon Forecast Chart with OHLC
Blueprint Section 5.1: Forecast vs Historical Price Chart
"""

import plotly.graph_objects as go
import pandas as pd
import numpy as np
from typing import Dict
from datetime import datetime, timedelta


def create_forecast_chart(
    historical_data: pd.DataFrame,
    predictions: Dict[int, float],
    current_price: float,
    symbol: str = "AAPL",
) -> go.Figure:
    """
    Create interactive forecast chart matching your screenshot

    Args:
        historical_data: DataFrame with OHLC data
        predictions: Dict mapping horizon -> predicted price
            Example: {1: 532.55, 7: 525.30, 14: 541.90, 28: 550.54}
        current_price: Latest close price
        symbol: Stock symbol

    Returns:
        Plotly figure with OHLC + predictions
    """

    fig = go.Figure()

    # 1. Add OHLC candlesticks (historical)
    fig.add_trace(
        go.Candlestick(
            x=historical_data.index,
            open=historical_data["open"],
            high=historical_data["high"],
            low=historical_data["low"],
            close=historical_data["close"],
            name="OHLC",
            increasing_line_color="#26a69a",  # Green
            decreasing_line_color="#ef5350",  # Red
            showlegend=True,
        )
    )

    # 2. Create future dates for predictions
    last_date = historical_data.index[-1]
    prediction_dates = []
    prediction_prices = []

    for horizon, price in sorted(predictions.items()):
        future_date = last_date + timedelta(days=horizon)
        prediction_dates.append(future_date)
        prediction_prices.append(price)

    # 3. Add prediction line (starts from current price)
    all_dates = [last_date] + prediction_dates
    all_prices = [current_price] + prediction_prices

    fig.add_trace(
        go.Scatter(
            x=all_dates,
            y=all_prices,
            mode="lines+markers",
            name="ML Predictions",
            line=dict(color="#2196F3", width=3),  # Blue
            marker=dict(size=8, color="#2196F3"),
            showlegend=True,
        )
    )

    # 4. Add prediction markers with labels
    for i, (horizon, price) in enumerate(sorted(predictions.items())):
        fig.add_annotation(
            x=prediction_dates[i],
            y=prediction_prices[i],
            text=f"t+{horizon}<br>${price:.2f}",
            showarrow=True,
            arrowhead=2,
            arrowsize=1,
            arrowwidth=2,
            arrowcolor="#2196F3",
            ax=0,
            ay=-40,
            bgcolor="white",
            bordercolor="#2196F3",
            borderwidth=2,
            font=dict(size=12, color="#2196F3"),
        )

    # 5. Layout matching your screenshot style
    fig.update_layout(
        title=dict(
            text=f"{symbol} Price Forecast - Multi-Horizon (Direct Method)",
            x=0.5,
            xanchor="center",
            font=dict(size=20, color="white"),
        ),
        xaxis=dict(
            title="Date",
            rangeslider=dict(visible=False),
            gridcolor="#333",
            color="white",
        ),
        yaxis=dict(title="Price ($)", gridcolor="#333", color="white"),
        plot_bgcolor="#1e1e1e",  # Dark background
        paper_bgcolor="#1e1e1e",
        font=dict(color="white"),
        hovermode="x unified",
        showlegend=True,
        legend=dict(
            x=0.02,
            y=0.98,
            bgcolor="rgba(0,0,0,0.5)",
            bordercolor="white",
            borderwidth=1,
        ),
        height=600,
    )

    return fig


def create_prediction_cards(predictions: Dict[int, float]) -> str:
    """
    Create HTML for prediction cards matching your screenshot

    Returns:
        HTML string for Streamlit
    """

    horizons = sorted(predictions.keys())

    html = '<div style="display: flex; gap: 20px; margin: 20px 0;">'

    for horizon in horizons:
        price = predictions[horizon]

        html += f"""
        <div style="
            flex: 1;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 20px;
            border-radius: 10px;
            text-align: center;
            box-shadow: 0 4px 6px rgba(0,0,0,0.3);
        ">
            <div style="color: rgba(255,255,255,0.8); font-size: 14px; margin-bottom: 5px;">
                t+{horizon} ⓘ
            </div>
            <div style="color: white; font-size: 32px; font-weight: bold;">
                ${price:.2f}
            </div>
        </div>
        """

    html += "</div>"

    return html


def create_prediction_table(predictions: Dict[int, float]) -> pd.DataFrame:
    """
    Create prediction table matching your screenshot

    Returns:
        DataFrame with t+n and predicted prices
    """

    data = []
    for horizon, price in sorted(predictions.items()):
        data.append({"Horizon": f"t+{horizon}", "Predicted Price": f"${price:.4f}"})

    return pd.DataFrame(data)
