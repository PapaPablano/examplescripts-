#!/usr/bin/env python3
"""
Reusable Plotly chart components for the Kaggle-inspired dashboard.
"""

import plotly.graph_objects as go
import pandas as pd
from typing import Sequence, Union


def create_candlestick_with_predictions(
    df: pd.DataFrame, predictions: Union[pd.Series, Sequence[float]]
) -> go.Figure:
    """
    Build a candlestick chart with an ML predictions overlay.

    Args:
        df: DataFrame indexed by datetime with columns ['Open','High','Low','Close']
        predictions: Series or array-like aligned to df.index

    Returns:
        Plotly Figure
    """
    fig = go.Figure()

    # Safeguard expected columns; allow lowercase as fallback
    cols = {c.lower(): c for c in df.columns}

    def get_col(name: str) -> str:
        return name if name in df.columns else cols.get(name.lower(), name)

    open_col = get_col("Open")
    high_col = get_col("High")
    low_col = get_col("Low")
    close_col = get_col("Close")

    fig.add_trace(
        go.Candlestick(
            x=df.index,
            open=df[open_col],
            high=df[high_col],
            low=df[low_col],
            close=df[close_col],
            name="OHLC",
        )
    )

    # Align predictions to index if Series
    pred_y = predictions
    if isinstance(predictions, pd.Series):
        # Align to df index if possible
        common = df.index.intersection(predictions.index)
        pred_y = predictions.loc[common]
        x_vals = common
    else:
        x_vals = df.index[: len(predictions)]

    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=pred_y,
            mode="lines",
            name="ML Predictions",
            line=dict(color="#20BEFF"),
        )
    )

    fig.update_layout(
        title="Stock Price with ML Overlay",
        xaxis_title="Date",
        yaxis_title="Price",
        template="plotly_dark",
        xaxis_rangeslider_visible=False,
    )
    return fig
