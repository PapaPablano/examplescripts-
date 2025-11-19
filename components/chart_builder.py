"""
Shim chart builder that returns a Plotly Figure for use across tests/pages.
"""

from __future__ import annotations

import plotly.graph_objects as go
import pandas as pd


def build_price_chart(df: pd.DataFrame, title: str = "Price") -> go.Figure:
    """Build and return a price chart figure.

    Accepts either ['Date','Close'] or lowercase variants. Returns a go.Figure.
    """
    date_col = "Date" if "Date" in df.columns else ("timestamp" if "timestamp" in df.columns else None)
    close_col = "Close" if "Close" in df.columns else ("close" if "close" in df.columns else None)
    if date_col is None or close_col is None:
        fig = go.Figure()
        fig.update_layout(title=f"{title} (no data)", template="plotly_white", height=500)
        return fig

    fig = go.Figure()
    fig.add_trace(
        go.Candlestick(
            x=df[date_col],
            open=df["Open"] if "Open" in df.columns else df.get("open"),
            high=df["High"] if "High" in df.columns else df.get("high"),
            low=df["Low"] if "Low" in df.columns else df.get("low"),
            close=df[close_col],
            name="Price",
        )
    ) if ("Open" in df.columns or "open" in df.columns) and ("High" in df.columns or "high" in df.columns) and ("Low" in df.columns or "low" in df.columns) else fig.add_trace(
        go.Scatter(x=df[date_col], y=df[close_col], mode="lines", name="Close")
    )

    fig.update_layout(title=title, template="plotly_white", height=500)
    return fig


__all__ = ["build_price_chart"]


