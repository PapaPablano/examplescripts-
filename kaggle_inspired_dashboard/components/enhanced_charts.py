#!/usr/bin/env python3
"""
Enhanced Chart Builder with Confidence Bands
Implements advanced visualization patterns from ML dashboard best practices.
"""

import logging
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
from typing import Dict, Optional

logger = logging.getLogger(__name__)


class EnhancedChartBuilder:
    """Build interactive charts with confidence bands and forecast overlays."""

    def __init__(self, theme_colors: Dict[str, str] = None):
        """
        Initialize chart builder with theme.

        Args:
            theme_colors: Dict of color keys -> hex values
        """
        self.colors = theme_colors or {
            "primary": "#20BEFF",
            "success": "#00D9A5",
            "danger": "#FF6B6B",
            "warning": "#FFB020",
            "background": "#1E1E2E",
            "surface": "#2A2A3E",
        }

    def plot_forecast_with_confidence_bands(
        self,
        historical: pd.DataFrame,
        forecast_df: pd.DataFrame,
        title: str = "Stock Price Forecast with Prediction Intervals",
        height: int = 600,
    ) -> go.Figure:
        """
        Create forecast chart with multiple confidence bands.

        Args:
            historical: Historical OHLCV DataFrame
            forecast_df: Forecast DataFrame with columns:
                ['mean', 'lower_80', 'upper_80', 'lower_95', 'upper_95']
            title: Chart title
            height: Chart height in pixels

        Returns:
            Plotly Figure object
        """
        fig = go.Figure()

        # Historical candlestick
        if "open" in historical.columns and "high" in historical.columns:
            fig.add_trace(
                go.Candlestick(
                    x=historical.index,
                    open=historical["open"],
                    high=historical["high"],
                    low=historical["low"],
                    close=historical["close"],
                    name="Historical Price",
                    increasing_line_color=self.colors["success"],
                    decreasing_line_color=self.colors["danger"],
                    hovertext=[
                        f"Date: {date.strftime('%Y-%m-%d')}<br>"
                        f"Open: ${row['open']:.2f}<br>"
                        f"High: ${row['high']:.2f}<br>"
                        f"Low: ${row['low']:.2f}<br>"
                        f"Close: ${row['close']:.2f}"
                        for date, row in historical.iterrows()
                    ],
                    hoverinfo="text",
                )
            )
        else:
            # Fallback to line chart
            fig.add_trace(
                go.Scatter(
                    x=historical.index,
                    y=historical["close"],
                    name="Historical Price",
                    line=dict(color=self.colors["primary"], width=2),
                    hovertemplate="%{x|%Y-%m-%d}<br>Close: $%{y:.2f}<extra></extra>",
                )
            )

        # Forecast mean
        fig.add_trace(
            go.Scatter(
                x=forecast_df.index,
                y=forecast_df["mean"],
                name="Forecast",
                line=dict(color=self.colors["warning"], width=2, dash="dash"),
                hovertemplate="%{x|%Y-%m-%d}<br>Forecast: $%{y:.2f}<extra></extra>",
            )
        )

        # 95% confidence band (wider, more transparent)
        if "upper_95" in forecast_df.columns:
            fig.add_trace(
                go.Scatter(
                    x=forecast_df.index,
                    y=forecast_df["upper_95"],
                    fill=None,
                    mode="lines",
                    line_color="rgba(0,0,0,0)",
                    showlegend=False,
                    hoverinfo="skip",
                )
            )

            fig.add_trace(
                go.Scatter(
                    x=forecast_df.index,
                    y=forecast_df["lower_95"],
                    fill="tonexty",
                    mode="lines",
                    line_color="rgba(0,0,0,0)",
                    name="95% Confidence",
                    fillcolor="rgba(255,176,32,0.2)",
                    hovertemplate="%{x|%Y-%m-%d}<br>95% CI: $%{y:.2f}<extra></extra>",
                )
            )

        # 80% confidence band (narrower, more opaque)
        if "upper_80" in forecast_df.columns:
            fig.add_trace(
                go.Scatter(
                    x=forecast_df.index,
                    y=forecast_df["upper_80"],
                    fill=None,
                    mode="lines",
                    line_color="rgba(0,0,0,0)",
                    showlegend=False,
                    hoverinfo="skip",
                )
            )

            fig.add_trace(
                go.Scatter(
                    x=forecast_df.index,
                    y=forecast_df["lower_80"],
                    fill="tonexty",
                    mode="lines",
                    line_color="rgba(0,0,0,0)",
                    name="80% Confidence",
                    fillcolor="rgba(255,176,32,0.4)",
                    hovertemplate="%{x|%Y-%m-%d}<br>80% CI: $%{y:.2f}<extra></extra>",
                )
            )

        # Layout
        fig.update_layout(
            title=title,
            xaxis_title="Date",
            yaxis_title="Price ($)",
            hovermode="x unified",
            height=height,
            template="plotly_dark",
            paper_bgcolor=self.colors["background"],
            plot_bgcolor=self.colors["surface"],
            xaxis=dict(
                rangeslider_visible=False,
                showgrid=True,
                gridcolor="rgba(128,128,128,0.2)",
            ),
            yaxis=dict(showgrid=True, gridcolor="rgba(128,128,128,0.2)"),
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
                bgcolor="rgba(0,0,0,0.3)",
            ),
        )

        logger.info("Created forecast chart with confidence bands")
        return fig

    def plot_price_with_volume(
        self, df: pd.DataFrame, symbol: str = "Stock", height: int = 600
    ) -> go.Figure:
        """
        Create price chart with volume subplot.

        Args:
            df: DataFrame with OHLCV data
            symbol: Stock symbol for title
            height: Chart height in pixels

        Returns:
            Plotly Figure object
        """
        fig = make_subplots(
            rows=2,
            cols=1,
            shared_xaxes=True,
            vertical_spacing=0.05,
            subplot_titles=(f"{symbol} - Price", "Volume"),
            row_heights=[0.7, 0.3],
        )

        # Candlestick
        fig.add_trace(
            go.Candlestick(
                x=df.index,
                open=df["open"],
                high=df["high"],
                low=df["low"],
                close=df["close"],
                name="Price",
                increasing_line_color=self.colors["success"],
                decreasing_line_color=self.colors["danger"],
            ),
            row=1,
            col=1,
        )

        # Volume bars
        colors = [
            (
                self.colors["success"]
                if row["close"] >= row["open"]
                else self.colors["danger"]
            )
            for _, row in df.iterrows()
        ]

        fig.add_trace(
            go.Bar(
                x=df.index,
                y=df["volume"],
                name="Volume",
                marker_color=colors,
                showlegend=False,
                hovertemplate="%{x|%Y-%m-%d}<br>Volume: %{y:,.0f}<extra></extra>",
            ),
            row=2,
            col=1,
        )

        # Layout
        fig.update_layout(
            height=height,
            template="plotly_dark",
            paper_bgcolor=self.colors["background"],
            plot_bgcolor=self.colors["surface"],
            xaxis_rangeslider_visible=False,
            hovermode="x unified",
        )

        fig.update_xaxes(showgrid=True, gridcolor="rgba(128,128,128,0.2)")
        fig.update_yaxes(showgrid=True, gridcolor="rgba(128,128,128,0.2)")

        logger.info("Created price+volume chart for %s", symbol)
        return fig

    def plot_model_disagreement(
        self, predictions: Dict[str, np.ndarray], dates: pd.DatetimeIndex
    ) -> go.Figure:
        """
        Visualize model disagreement (uncertainty).

        Args:
            predictions: Dict of model_name -> predictions
            dates: DatetimeIndex for x-axis

        Returns:
            Plotly Figure object
        """
        fig = go.Figure()

        # Plot each model's predictions
        for model_name, preds in predictions.items():
            fig.add_trace(
                go.Scatter(
                    x=dates,
                    y=preds,
                    name=model_name,
                    mode="lines",
                    line=dict(width=2),
                    opacity=0.7,
                )
            )

        # Ensemble mean
        pred_array = np.array(list(predictions.values()))
        mean_pred = np.mean(pred_array, axis=0)
        std_pred = np.std(pred_array, axis=0)

        fig.add_trace(
            go.Scatter(
                x=dates,
                y=mean_pred,
                name="Ensemble Mean",
                line=dict(color=self.colors["primary"], width=3),
            )
        )

        # Disagreement band
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=mean_pred + std_pred,
                fill=None,
                mode="lines",
                line_color="rgba(0,0,0,0)",
                showlegend=False,
                hoverinfo="skip",
            )
        )

        fig.add_trace(
            go.Scatter(
                x=dates,
                y=mean_pred - std_pred,
                fill="tonexty",
                mode="lines",
                line_color="rgba(0,0,0,0)",
                name="Model Disagreement (±1σ)",
                fillcolor=f'rgba({int(self.colors["warning"][1:3], 16)}, '
                f'{int(self.colors["warning"][3:5], 16)}, '
                f'{int(self.colors["warning"][5:7], 16)}, 0.3)',
            )
        )

        fig.update_layout(
            title="Model Predictions & Ensemble Disagreement",
            xaxis_title="Date",
            yaxis_title="Predicted Price ($)",
            hovermode="x unified",
            height=500,
            template="plotly_dark",
            paper_bgcolor=self.colors["background"],
            plot_bgcolor=self.colors["surface"],
        )

        logger.info("Created model disagreement chart")
        return fig

    def plot_performance_metrics(
        self, metrics: Dict[str, float], title: str = "Model Performance"
    ) -> go.Figure:
        """
        Visualize backtest performance metrics.

        Args:
            metrics: Dict of metric_name -> value
            title: Chart title

        Returns:
            Plotly Figure object
        """
        metric_names = list(metrics.keys())
        metric_values = list(metrics.values())

        fig = go.Figure(
            data=[
                go.Bar(
                    x=metric_names,
                    y=metric_values,
                    marker_color=self.colors["primary"],
                    text=[f"{v:.3f}" for v in metric_values],
                    textposition="auto",
                    hovertemplate="%{x}: %{y:.4f}<extra></extra>",
                )
            ]
        )

        fig.update_layout(
            title=title,
            xaxis_title="Metric",
            yaxis_title="Value",
            height=400,
            template="plotly_dark",
            paper_bgcolor=self.colors["background"],
            plot_bgcolor=self.colors["surface"],
        )

        logger.info("Created performance metrics chart")
        return fig
