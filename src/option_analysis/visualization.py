"""Interactive Plotly visualizations for pipeline outputs."""

from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

CONFIDENCE_Z_SCORE = 1.96


def _prepare_predictions(predictions: pd.DataFrame) -> pd.DataFrame:
    frame = predictions.copy()
    frame = frame.sort_values("timestamp")
    frame["error"] = frame["target"] - frame["prediction"]
    frame["abs_error"] = frame["error"].abs()
    with np.errstate(divide="ignore", invalid="ignore"):
        frame["pct_error"] = np.where(
            frame["target"] != 0,
            frame["error"] / frame["target"] * 100.0,
            np.nan,
        )
    std_error = float(frame["error"].std(ddof=0) or 0.0)
    upper = frame["prediction"] + CONFIDENCE_Z_SCORE * std_error
    lower = frame["prediction"] - CONFIDENCE_Z_SCORE * std_error
    frame["upper_band"] = upper
    frame["lower_band"] = lower
    return frame


def plot_predictions_with_confidence(
    predictions: pd.DataFrame,
    confidence_level: float = 0.95,
) -> go.Figure:
    """Create an interactive chart for predictions vs actuals with confidence bands."""

    if predictions.empty:
        raise ValueError("Predictions frame is empty")

    frame = _prepare_predictions(predictions)

    fig = make_subplots(
        rows=2,
        cols=1,
        row_heights=[0.7, 0.3],
        subplot_titles=("Predictions vs Actuals", "Prediction Error"),
        vertical_spacing=0.1,
        specs=[[{"secondary_y": False}], [{"secondary_y": False}]],
    )

    fig.add_trace(
        go.Scatter(
            x=frame["timestamp"],
            y=frame["upper_band"],
            mode="lines",
            line=dict(width=0),
            showlegend=False,
            hoverinfo="skip",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=frame["timestamp"],
            y=frame["lower_band"],
            mode="lines",
            line=dict(width=0),
            fill="tonexty",
            fillcolor="rgba(99, 102, 241, 0.2)",
            name=f"{int(confidence_level * 100)}% Confidence",
            hoverinfo="skip",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=frame["timestamp"],
            y=frame["target"],
            mode="lines+markers",
            name="Actual",
            line=dict(color="#0ea5e9", width=2),
            marker=dict(size=4),
            hovertemplate="Actual:<br>Date=%{x|%Y-%m-%d}<br>Price=%{y:.2f}<extra></extra>",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=frame["timestamp"],
            y=frame["prediction"],
            mode="lines+markers",
            name="Prediction",
            line=dict(color="#f97316", width=2, dash="dot"),
            marker=dict(size=4, symbol="diamond"),
            hovertemplate="Prediction:<br>Date=%{x|%Y-%m-%d}<br>Price=%{y:.2f}<extra></extra>",
        ),
        row=1,
        col=1,
    )

    error_colors = np.where(frame["error"] > 0, "#ef4444", "#10b981")
    fig.add_trace(
        go.Bar(
            x=frame["timestamp"],
            y=frame["error"],
            name="Error",
            marker=dict(color=error_colors.tolist()),
            hovertemplate="Error:<br>Date=%{x|%Y-%m-%d}<br>Error=%{y:.2f}<extra></extra>",
        ),
        row=2,
        col=1,
    )
    fig.add_hline(y=0.0, line_dash="dash", line_color="gray", row=2, col=1)

    fig.update_layout(
        title="Predictions Dashboard",
        hovermode="x unified",
        height=700,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
        margin=dict(l=60, r=60, t=80, b=60),
    )
    fig.update_xaxes(title_text="Date", row=1, col=1)
    fig.update_xaxes(title_text="Date", row=2, col=1, rangeslider=dict(visible=True, thickness=0.05))
    fig.update_yaxes(title_text="Price", row=1, col=1)
    fig.update_yaxes(title_text="Error", row=2, col=1)
    return fig


def plot_volatility_forecast_interactive(
    history: pd.DataFrame,
    forecast: pd.DataFrame,
    show_regimes: bool = True,
) -> go.Figure:
    """Visualize historical prices and forecasted volatility regimes."""

    if history.empty:
        raise ValueError("History frame is empty")
    if forecast.empty:
        raise ValueError("Forecast frame is empty")

    hist = history.copy()
    hist["returns"] = np.log(hist["close"] / hist["close"].shift(1))
    hist["realized_vol"] = hist["returns"].rolling(window=20).std() * np.sqrt(252.0)

    fore = forecast.copy()
    fore["volatility_annual"] = fore["volatility"] * np.sqrt(252.0)

    if show_regimes:
        vol_25 = float(fore["volatility_annual"].quantile(0.25))
        vol_75 = float(fore["volatility_annual"].quantile(0.75))
        fore["regime"] = pd.cut(
            fore["volatility_annual"],
            bins=[0.0, vol_25, vol_75, float("inf")],
            labels=["Low", "Normal", "High"],
        )

    fig = make_subplots(
        rows=2,
        cols=1,
        row_heights=[0.6, 0.4],
        subplot_titles=("Price History", "Volatility Forecast"),
        vertical_spacing=0.12,
        specs=[[{"secondary_y": False}], [{"secondary_y": False}]],
    )

    fig.add_trace(
        go.Candlestick(
            x=hist["timestamp"],
            open=hist.get("open", hist["close"]),
            high=hist.get("high", hist["close"]),
            low=hist.get("low", hist["close"]),
            close=hist["close"],
            name="Price",
        ),
        row=1,
        col=1,
    )

    fig.add_trace(
        go.Scatter(
            x=hist["timestamp"],
            y=hist["realized_vol"] * 100.0,
            mode="lines",
            name="Realized Vol (20d)",
            line=dict(color="#6b7280", dash="dot"),
        ),
        row=2,
        col=1,
    )

    if show_regimes and "regime" in fore:
        color_map = {"Low": "#10b981", "Normal": "#3b82f6", "High": "#ef4444"}
        for regime, group in fore.groupby("regime"):
            fig.add_trace(
                go.Scatter(
                    x=group["timestamp"],
                    y=group["volatility_annual"] * 100.0,
                    mode="markers+lines",
                    name=f"{regime} Regime",
                    marker=dict(color=color_map.get(regime, "#6366f1"), size=8),
                ),
                row=2,
                col=1,
            )
    else:
        fig.add_trace(
            go.Scatter(
                x=fore["timestamp"],
                y=fore["volatility_annual"] * 100.0,
                mode="markers+lines",
                name="Vol Forecast",
                marker=dict(color="#6366f1", size=6),
            ),
            row=2,
            col=1,
        )

    fig.update_layout(
        title="ARIMA-GARCH Volatility Outlook",
        height=800,
        hovermode="x unified",
        showlegend=True,
        margin=dict(l=60, r=60, t=80, b=60),
    )
    fig.update_xaxes(title_text="Date", row=1, col=1)
    fig.update_xaxes(title_text="Date", row=2, col=1, rangeslider=dict(visible=True, thickness=0.05))
    fig.update_yaxes(title_text="Price", row=1, col=1)
    fig.update_yaxes(title_text="Volatility (%)", row=2, col=1)
    return fig


def plot_comprehensive_results(
    predictions: pd.DataFrame,
    forecast: pd.DataFrame,
    metrics: Dict[str, float],
) -> go.Figure:
    """Create a four-panel dashboard summarizing predictions and volatility."""

    if predictions.empty:
        raise ValueError("Predictions frame is empty")

    pred = predictions.copy()
    pred["error"] = pred["target"] - pred["prediction"]

    fore = forecast.copy()
    regime_ready = False
    if not fore.empty and "volatility" in fore:
        vol_25 = float(fore["volatility"].quantile(0.25))
        vol_75 = float(fore["volatility"].quantile(0.75))
        fore["regime"] = pd.cut(
            fore["volatility"],
            bins=[0.0, vol_25, vol_75, float("inf")],
            labels=["Low", "Normal", "High"],
        )
        regime_ready = True

    fig = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=(
            "Predictions vs Actuals",
            "Error Distribution",
            "Volatility Forecast",
            "Model Metrics",
        ),
        specs=[[{"type": "scatter"}, {"type": "histogram"}], [{"type": "scatter"}, {"type": "table"}]],
        vertical_spacing=0.12,
        horizontal_spacing=0.10,
    )

    fig.add_trace(
        go.Scatter(
            x=pred["timestamp"],
            y=pred["target"],
            mode="lines",
            name="Actual",
            line=dict(color="#0ea5e9", width=2),
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=pred["timestamp"],
            y=pred["prediction"],
            mode="lines",
            name="Prediction",
            line=dict(color="#f97316", width=2, dash="dot"),
        ),
        row=1,
        col=1,
    )

    fig.add_trace(
        go.Histogram(
            x=pred["error"],
            name="Error Distribution",
            nbinsx=30,
            marker=dict(color="#6366f1"),
        ),
        row=1,
        col=2,
    )
    mean_error = float(pred["error"].mean())
    fig.add_vline(x=mean_error, line_dash="dash", line_color="#ef4444", row=1, col=2)

    if regime_ready:
        color_map = {"Low": "#10b981", "Normal": "#3b82f6", "High": "#ef4444"}
        for regime, group in fore.groupby("regime"):
            fig.add_trace(
                go.Scatter(
                    x=group["timestamp"],
                    y=group["volatility"] * 100.0,
                    mode="markers",
                    name=f"{regime} Vol",
                    marker=dict(color=color_map.get(regime, "#6366f1"), size=8),
                ),
                row=2,
                col=1,
            )
    else:
        fig.add_trace(
            go.Scatter(
                x=pred["timestamp"],
                y=np.zeros(len(pred)),
                mode="markers",
                name="Volatility Unavailable",
                marker=dict(color="#9ca3af", size=6),
            ),
            row=2,
            col=1,
        )

    metrics_rows = [
        ["MAE", f"${metrics.get('mae', 0.0):.2f}"],
        ["RMSE", f"${metrics.get('rmse', 0.0):.2f}"],
        ["MAPE", f"{metrics.get('mape', 0.0) * 100.0:.2f}%"],
        ["Data Points", str(len(pred))],
        ["Forecast Horizon", str(len(fore) if not fore.empty else 0)],
        ["Model", "EGARCH(1,0,1)"],
    ]
    columns = [list(col) for col in zip(*metrics_rows)] if metrics_rows else [[], []]
    row_colors = ["#f9fafb" if idx % 2 == 0 else "#f3f4f6" for idx in range(len(metrics_rows))]

    fig.add_trace(
        go.Table(
            header=dict(values=["Metric", "Value"], fill_color="#1f2937", font=dict(color="white", size=14)),
            cells=dict(
                values=columns,
                fill_color=[row_colors, row_colors],
                align="left",
                font=dict(size=12),
            ),
        ),
        row=2,
        col=2,
    )

    fig.update_layout(
        title="Pipeline Results Dashboard",
        height=820,
        showlegend=True,
        hovermode="closest",
        margin=dict(l=60, r=60, t=90, b=60),
    )
    fig.update_xaxes(title_text="Date", row=1, col=1)
    fig.update_xaxes(title_text="Error", row=1, col=2)
    fig.update_xaxes(title_text="Date", row=2, col=1)
    fig.update_yaxes(title_text="Price", row=1, col=1)
    fig.update_yaxes(title_text="Count", row=1, col=2)
    fig.update_yaxes(title_text="Volatility (%)", row=2, col=1)
    return fig
