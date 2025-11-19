"""Utilities for summarising trend-based forecast signals.

This module converts ARIMA-GARCH return forecasts into clear LONG, SHORT, or
HOLD recommendations by comparing the last observed price to the forecasted end
price. It also provides visualisation and Streamlit helpers to surface these
insights inside the dashboard.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Dict, Iterable, Tuple

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

Z_SCORE_95 = 1.96
DEFAULT_NOISE_THRESHOLD = 0.5  # percent change considered noise


@dataclass(frozen=True)
class TrendSignal:
    """Core signal output comparing last known price to forecasted price."""

    last_price: float
    final_price: float
    price_change: float
    pct_change: float
    signal: str
    confidence: float
    avg_volatility_pct: float
    total_volatility_pct: float
    risk_reward: float
    forecast_days: int
    noise_threshold: float
    cumulative_growth: float


def _prepare_forecast_frame(forecast: pd.DataFrame) -> pd.DataFrame:
    """Return forecast sorted by timestamp with numeric mean/vol columns."""

    required = {"timestamp", "mean", "volatility"}
    missing = required - set(forecast.columns)
    if missing:
        raise ValueError(f"Forecast frame missing required columns: {sorted(missing)}")

    prepared = forecast.copy()
    prepared["mean"] = pd.to_numeric(prepared["mean"], errors="coerce")
    prepared["volatility"] = pd.to_numeric(prepared["volatility"], errors="coerce").fillna(0.0)
    prepared["timestamp"] = pd.to_datetime(prepared["timestamp"], errors="coerce")
    prepared = prepared.dropna(subset=["timestamp", "mean"])
    if prepared.empty:
        raise ValueError("Forecast frame is empty after cleaning")

    prepared["timestamp"] = prepared["timestamp"].dt.tz_localize(None)
    prepared = prepared.sort_values("timestamp").reset_index(drop=True)
    return prepared


def generate_trend_signal(
    last_close: float,
    garch_forecast: pd.DataFrame,
    noise_threshold: float = DEFAULT_NOISE_THRESHOLD,
    *,
    prepared: bool = False,
) -> TrendSignal:
    """Compare the last price to the final forecasted price and emit a signal."""

    if last_close <= 0:
        raise ValueError("last_close must be positive")

    forecast = garch_forecast if prepared else _prepare_forecast_frame(garch_forecast)
    returns = forecast["mean"].to_numpy(dtype=float)
    volatilities = forecast["volatility"].to_numpy(dtype=float)

    growth_factors = 1.0 + returns
    cumulative_growth = float(np.prod(growth_factors))
    final_price = float(last_close * cumulative_growth)
    price_change = final_price - last_close
    pct_change = (price_change / last_close) * 100.0

    avg_volatility = float(np.nanmean(np.abs(volatilities)))
    avg_volatility_pct = avg_volatility * 100.0
    total_volatility_pct = avg_volatility_pct * math.sqrt(len(forecast))

    signal = "HOLD"
    confidence = 0.0
    threshold = float(noise_threshold)

    if pct_change > threshold:
        signal = "LONG"
    elif pct_change < -threshold:
        signal = "SHORT"

    if signal != "HOLD" and avg_volatility_pct > 0:
        confidence = min(abs(pct_change) / avg_volatility_pct, 1.0)

    risk_reward = abs(pct_change) / avg_volatility_pct if avg_volatility_pct > 0 else 0.0

    return TrendSignal(
        last_price=last_close,
        final_price=final_price,
        price_change=price_change,
        pct_change=pct_change,
        signal=signal,
        confidence=confidence,
        avg_volatility_pct=avg_volatility_pct,
        total_volatility_pct=total_volatility_pct,
        risk_reward=risk_reward,
        forecast_days=len(forecast),
        noise_threshold=threshold,
        cumulative_growth=cumulative_growth,
    )


def method_1_basic_trend(
    last_close: float,
    garch_forecast: pd.DataFrame,
    *,
    prepared: bool = False,
) -> Tuple[pd.DataFrame, TrendSignal]:
    """Return price path using cumulative returns plus the core signal."""

    forecast = garch_forecast if prepared else _prepare_forecast_frame(garch_forecast)
    price_path = forecast.copy()

    prices = np.empty(len(price_path), dtype=float)
    for idx, ret in enumerate(price_path["mean"].to_numpy(dtype=float)):
        if idx == 0:
            prices[idx] = last_close * (1.0 + ret)
        else:
            prices[idx] = prices[idx - 1] * (1.0 + ret)
    price_path["price"] = prices

    band_multiplier = Z_SCORE_95 * price_path["volatility"].to_numpy(dtype=float)
    price_path["upper_95"] = price_path["price"] * (1.0 + band_multiplier)
    price_path["lower_95"] = price_path["price"] * (1.0 - band_multiplier)

    signal_info = generate_trend_signal(last_close, forecast, prepared=True)
    return price_path, signal_info


def method_3_monte_carlo_trend(
    last_close: float,
    garch_forecast: pd.DataFrame,
    n_simulations: int = 1000,
    *,
    prepared: bool = False,
    random_state: int = 42,
) -> Dict[str, float | np.ndarray]:
    """Monte Carlo simulation focused on the final price distribution."""

    if n_simulations <= 0:
        raise ValueError("n_simulations must be positive")

    forecast = garch_forecast if prepared else _prepare_forecast_frame(garch_forecast)
    returns = forecast["mean"].to_numpy(dtype=float)
    volatilities = forecast["volatility"].to_numpy(dtype=float)

    rng = np.random.default_rng(random_state)
    final_prices = np.empty(n_simulations, dtype=float)

    for sim in range(n_simulations):
        price = float(last_close)
        for mean_ret, sigma in zip(returns, volatilities):
            draw = rng.normal(loc=mean_ret, scale=sigma)
            price *= 1.0 + draw
        final_prices[sim] = price

    median_price = float(np.median(final_prices))
    mean_price = float(np.mean(final_prices))
    std_price = float(np.std(final_prices))
    prob_profit = float(np.mean(final_prices > last_close))

    pct_change = ((median_price - last_close) / last_close) * 100.0
    signal = "HOLD"
    if pct_change > DEFAULT_NOISE_THRESHOLD:
        signal = "LONG"
    elif pct_change < -DEFAULT_NOISE_THRESHOLD:
        signal = "SHORT"

    confidence = max(0.0, min(abs(prob_profit - 0.5) * 2.0, 1.0))

    return {
        "last_price": float(last_close),
        "final_median": median_price,
        "final_mean": mean_price,
        "final_std": std_price,
        "price_change": median_price - last_close,
        "pct_change": pct_change,
        "prob_profit": prob_profit,
        "signal": signal,
        "confidence": confidence,
        "final_prices": final_prices,
    }


def method_4_combined_trend(
    last_close: float,
    garch_forecast: pd.DataFrame,
    *,
    xgboost_final: float | None = None,
    prepared: bool = False,
) -> Dict[str, float]:
    """Blend GARCH and XGBoost outputs into a final position estimate."""

    forecast = garch_forecast if prepared else _prepare_forecast_frame(garch_forecast)
    garch_signal = generate_trend_signal(last_close, forecast, prepared=True)
    garch_final = garch_signal.final_price

    blended_final = garch_final
    if xgboost_final is not None and np.isfinite(xgboost_final):
        blended_final = 0.7 * float(xgboost_final) + 0.3 * garch_final

    price_change = blended_final - last_close
    pct_change = (price_change / last_close) * 100.0

    signal = "HOLD"
    if pct_change > DEFAULT_NOISE_THRESHOLD:
        signal = "LONG"
    elif pct_change < -DEFAULT_NOISE_THRESHOLD:
        signal = "SHORT"

    confidence = min(abs(pct_change) / 5.0, 1.0) if signal != "HOLD" else 0.0

    return {
        "last_price": float(last_close),
        "garch_final": garch_final,
        "xgboost_final": None if xgboost_final is None else float(xgboost_final),
        "blended_final": blended_final,
        "price_change": price_change,
        "pct_change": pct_change,
        "signal": signal,
        "confidence": confidence,
    }


def method_7_enhanced_signal(
    last_close: float,
    garch_forecast: pd.DataFrame,
    *,
    prepared: bool = False,
) -> Dict[str, float]:
    """Enhanced trading signal that layers conviction and sizing."""

    forecast = garch_forecast if prepared else _prepare_forecast_frame(garch_forecast)
    core = generate_trend_signal(last_close, forecast, prepared=True)

    cumulative_return_pct = (core.cumulative_growth - 1.0) * 100.0
    total_vol_pct = core.total_volatility_pct
    sharpe_like = 0.0
    if total_vol_pct > 0:
        sharpe_like = cumulative_return_pct / total_vol_pct

    conviction = "NONE"
    position_size = 0.0
    abs_change = abs(core.pct_change)
    if abs_change > 2.0 and sharpe_like > 0.3:
        conviction = "HIGH"
        position_size = 1.0
    elif abs_change > 1.0 and sharpe_like > 0.15:
        conviction = "MEDIUM"
        position_size = 0.5
    elif abs_change > core.noise_threshold:
        conviction = "LOW"
        position_size = 0.25

    return {
        "signal": core.signal,
        "pct_change": core.pct_change,
        "confidence": core.confidence,
        "cumulative_return_pct": cumulative_return_pct,
        "sharpe_like": sharpe_like,
        "conviction": conviction,
        "position_size": position_size,
        "final_price": core.final_price,
        "last_price": core.last_price,
    }


def _compile_comparison_rows(
    last_close: float,
    prepared_forecast: pd.DataFrame,
    methods: Iterable[str],
    *,
    xgboost_final: float | None,
) -> Tuple[pd.DataFrame, Dict[str, Dict[str, float]]]:
    """Build comparison rows across configured methods."""

    breakdown: Dict[str, Dict[str, float]] = {}
    rows: list[dict[str, object]] = []

    if "m1" in methods:
        _, sig = method_1_basic_trend(last_close, prepared_forecast, prepared=True)
        breakdown["m1"] = asdict(sig)
        rows.append(
            {
                "Method": "M1: Basic Trend (Simple)",
                "Last_Price": last_close,
                "Final_Price": sig.final_price,
                "Change_%": sig.pct_change,
                "Signal": sig.signal,
                "Confidence": sig.confidence,
            }
        )

    if "m3" in methods:
        m3 = method_3_monte_carlo_trend(last_close, prepared_forecast, prepared=True)
        breakdown["m3"] = m3
        rows.append(
            {
                "Method": "M3: Monte Carlo (Rigorous)",
                "Last_Price": m3["last_price"],
                "Final_Price": m3["final_median"],
                "Change_%": m3["pct_change"],
                "Signal": m3["signal"],
                "Confidence": m3["confidence"],
            }
        )

    if "m4" in methods:
        m4 = method_4_combined_trend(last_close, prepared_forecast, xgboost_final=xgboost_final, prepared=True)
        breakdown["m4"] = m4
        rows.append(
            {
                "Method": "M4: Combined (XGB+GARCH)",
                "Last_Price": m4["last_price"],
                "Final_Price": m4["blended_final"],
                "Change_%": m4["pct_change"],
                "Signal": m4["signal"],
                "Confidence": m4["confidence"],
            }
        )

    if "m7" in methods:
        m7 = method_7_enhanced_signal(last_close, prepared_forecast, prepared=True)
        breakdown["m7"] = m7
        rows.append(
            {
                "Method": "M7: Enhanced (Trading Signals)",
                "Last_Price": m7["last_price"],
                "Final_Price": m7["final_price"],
                "Change_%": m7["pct_change"],
                "Signal": m7["signal"],
                "Confidence": m7["confidence"],
            }
        )

    comparison = pd.DataFrame(rows)
    if comparison.empty:
        raise ValueError("No comparison rows were generated")

    return comparison, breakdown


def generate_summary_report(
    last_close: float,
    garch_forecast: pd.DataFrame,
    *,
    xgboost_final: float | None = None,
    noise_threshold: float = DEFAULT_NOISE_THRESHOLD,
) -> Dict[str, object]:
    """Aggregate multiple methods into a single actionable summary."""

    prepared = _prepare_forecast_frame(garch_forecast)
    core_signal = generate_trend_signal(last_close, prepared, noise_threshold=noise_threshold, prepared=True)

    comparison, breakdown = _compile_comparison_rows(
        last_close,
        prepared,
        methods=("m1", "m3", "m4", "m7"),
        xgboost_final=xgboost_final,
    )

    signal_counts = comparison["Signal"].value_counts()
    consensus_signal = signal_counts.idxmax()
    consensus_strength = signal_counts.max() / len(comparison)

    avg_final_price = float(comparison["Final_Price"].mean())
    avg_change_pct = float(comparison["Change_%"].mean())
    avg_confidence = float(comparison["Confidence"].mean())

    summary_text = (
        f"Comparing last known value (${last_close:.2f}) to final forecast "
        f"(${core_signal.final_price:.2f}) over {core_signal.forecast_days} day"
        f"{'s' if core_signal.forecast_days != 1 else ''}"
    )

    return {
        "last_known_value": core_signal.last_price,
        "final_forecast": core_signal.final_price,
        "net_change": core_signal.price_change,
        "net_change_pct": core_signal.pct_change,
        "forecast_horizon_days": core_signal.forecast_days,
        "consensus_signal": consensus_signal,
        "consensus_strength": consensus_strength,
        "avg_confidence": avg_confidence,
        "avg_daily_volatility_pct": core_signal.avg_volatility_pct,
        "summary_text": summary_text,
        "comparison_table": comparison,
        "method_breakdown": breakdown,
        "avg_final_price": avg_final_price,
        "avg_change_pct": avg_change_pct,
        "noise_threshold": core_signal.noise_threshold,
        "prepared_forecast": prepared,
    }


def plot_trend_analysis(
    last_close: float,
    garch_forecast: pd.DataFrame,
    summary: Dict[str, object],
) -> go.Figure:
    """Build a multi-panel Plotly chart showing price path and signals."""

    prepared = summary.get("prepared_forecast")
    if prepared is None:
        prepared = _prepare_forecast_frame(garch_forecast)
    price_path, _ = method_1_basic_trend(last_close, prepared, prepared=True)

    final_price = float(summary["final_forecast"])
    horizon = int(summary["forecast_horizon_days"])

    fig = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=(
            "Price Path",
            "Final Price Distribution",
            "Method Comparison",
            "Signal Summary",
        ),
        specs=[[{"type": "scatter"}, {"type": "histogram"}], [{"type": "bar"}, {"type": "indicator"}]],
        vertical_spacing=0.12,
        horizontal_spacing=0.12,
    )

    fig.add_trace(
        go.Scatter(
            x=price_path["timestamp"],
            y=price_path["price"],
            name="Forecast Path",
            mode="lines+markers",
            line=dict(color="#2563eb", width=2),
        ),
        row=1,
        col=1,
    )

    fig.add_trace(
        go.Scatter(
            x=[price_path["timestamp"].iloc[0]],
            y=[last_close],
            name="Last Known",
            mode="markers",
            marker=dict(color="#16a34a", size=12, symbol="diamond"),
        ),
        row=1,
        col=1,
    )

    fig.add_trace(
        go.Scatter(
            x=[price_path["timestamp"].iloc[-1]],
            y=[final_price],
            name="Final Forecast",
            mode="markers",
            marker=dict(color="#dc2626", size=12, symbol="diamond"),
        ),
        row=1,
        col=1,
    )

    fig.add_annotation(
        x=price_path["timestamp"].iloc[0],
        y=last_close,
        ax=price_path["timestamp"].iloc[-1],
        ay=final_price,
        xref="x1",
        yref="y1",
        axref="x1",
        ayref="y1",
        showarrow=True,
        arrowhead=2,
        arrowwidth=2,
        arrowcolor="#fb923c",
    )

    method_details = summary.get("method_breakdown", {})
    m3 = method_details.get("m3")
    if m3 and "final_prices" in m3:
        fig.add_trace(
            go.Histogram(
                x=m3["final_prices"],
                nbinsx=30,
                name="Monte Carlo",
                marker=dict(color="#7c3aed", opacity=0.7),
            ),
            row=1,
            col=2,
        )
        fig.add_vline(
            x=m3["final_median"],
            line_dash="dash",
            line_color="#dc2626",
            annotation=dict(text="Median", showarrow=False, font=dict(color="#dc2626")),
            row=1,
            col=2,
        )

    comparison = summary["comparison_table"]
    fig.add_trace(
        go.Bar(
            x=comparison["Method"],
            y=comparison["Change_%"],
            name="Percent Change",
            marker=dict(color=comparison["Change_%"], colorscale="RdYlGn"),
            text=[f"{val:+.2f}%" for val in comparison["Change_%"]],
            textposition="auto",
        ),
        row=2,
        col=1,
    )

    fig.add_trace(
        go.Indicator(
            mode="number+delta",
            value=final_price,
            number={"prefix": "$", "valueformat": ".2f"},
            delta={"reference": last_close, "valueformat": ".2f", "relative": False},
            title={"text": f"Signal: {summary['consensus_signal']}"},
        ),
        row=2,
        col=2,
    )

    fig.update_layout(
        height=820,
        showlegend=False,
        hovermode="x unified",
        title=f"Trend Analysis: {horizon}-day outlook",
    )
    return fig


def display_forecast_summary(summary: Dict[str, object]) -> None:
    """Render the forecast summary inside Streamlit."""

    try:
        import streamlit as st
    except ImportError as exc:  # pragma: no cover - Streamlit not available during some tests
        raise RuntimeError("Streamlit is required to display the forecast summary") from exc

    last_value = float(summary["last_known_value"])
    final_forecast = float(summary["final_forecast"])
    horizon = int(summary["forecast_horizon_days"])
    net_change_pct = float(summary["net_change_pct"])
    net_change = float(summary["net_change"])
    signal = str(summary["consensus_signal"])
    confidence = float(summary["avg_confidence"])
    consensus_strength = float(summary["consensus_strength"])
    avg_volatility = float(summary["avg_daily_volatility_pct"])

    st.header("Forecast Summary")
    col1, col2, col3 = st.columns(3)
    col1.metric("Last Known Value", f"${last_value:.2f}", help="Latest confirmed close price")
    col1.caption("Confirmed close")

    col2.metric(
        "Final Forecast",
        f"${final_forecast:.2f}",
        help=f"Predicted price {horizon} day{'s' if horizon != 1 else ''} ahead",
    )
    col2.caption(f"{horizon} day outlook")

    col3.metric(
        "Net Change",
        f"{net_change_pct:+.2f}%",
        delta=f"${net_change:+.2f}",
        help="Difference between last known value and final forecast",
    )
    col3.caption("Forecasted move")

    st.subheader(f"Signal: {signal}")
    st.caption(
        f"Confidence {confidence:.0%} | Consensus strength {consensus_strength:.0%}"
    )
    st.caption(
        f"Average daily volatility {avg_volatility:.2f}% | Noise threshold {summary['noise_threshold']:.2f}%"
    )

    st.info(summary["summary_text"])

    st.subheader("Method Comparison")
    comparison = summary["comparison_table"]
    display_table = comparison.rename(
        columns={
            "Method": "Method",
            "Last_Price": "Last Known",
            "Final_Price": "Final Forecast",
            "Change_%": "Change %",
            "Signal": "Signal",
            "Confidence": "Confidence",
        }
    )
    styled = display_table.style.format(
        {
            "Last Known": "${:.2f}",
            "Final Forecast": "${:.2f}",
            "Change %": "{:+.2f}%",
            "Confidence": "{:.0%}",
        }
    )
    st.dataframe(styled, use_container_width=True)

    st.caption(
        "Signals compare the last confirmed price against the end of the forecast horizon;"
        " confidence reflects each method's internal scoring on a zero to one scale."
    )
