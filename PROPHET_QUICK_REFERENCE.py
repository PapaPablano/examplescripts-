"""
PROPHET MODEL - QUICK REFERENCE
Blueprint Section 3.2 + 4.3
"""

# ═══════════════════════════════════════════════════════════════════════
# INSTALLATION
# ═══════════════════════════════════════════════════════════════════════
"""
pip install prophet
"""

# ═══════════════════════════════════════════════════════════════════════
# BASIC USAGE
# ═══════════════════════════════════════════════════════════════════════

from kaggle_inspired_dashboard.models.prophet_model import ProphetModel

# 1. Initialize
model = ProphetModel(
    yearly_seasonality=True,  # Detect yearly patterns
    weekly_seasonality=True,  # Detect weekly patterns
    daily_seasonality=False,  # Usually False for stocks
    changepoint_prior_scale=0.05,  # Trend flexibility (0.001-0.5)
    seasonality_prior_scale=10.0,  # Seasonality flexibility (0.01-10)
    interval_width=0.95,  # Prediction interval (0.80-0.99)
)

# 2. Train on historical data (DataFrame with DatetimeIndex)
model.train(data, target_col="close")

# 3. Generate forecast
forecast = model.predict(periods=28)  # 28-day forecast

# 4. Access predictions
predictions = forecast["yhat"]  # Point predictions
lower_bound = forecast["yhat_lower"]  # Lower 95% bound
upper_bound = forecast["yhat_upper"]  # Upper 95% bound

# ═══════════════════════════════════════════════════════════════════════
# COMPONENT DECOMPOSITION
# ═══════════════════════════════════════════════════════════════════════

components = model.predict_components(periods=28)

trend = components["trend"]  # Long-term trend
yearly = components["yearly"]  # Yearly seasonality
weekly = components["weekly"]  # Weekly seasonality
monthly = components["monthly"]  # Monthly seasonality (custom)
lower = components["lower_bound"]  # Lower bound
upper = components["upper_bound"]  # Upper bound

# ═══════════════════════════════════════════════════════════════════════
# WHEN TO USE PROPHET
# ═══════════════════════════════════════════════════════════════════════

"""
✅ USE PROPHET WHEN:
  • Strong seasonal patterns (retail, finance)
  • Multiple seasons of data (1+ years)
  • Need uncertainty estimates (prediction intervals)
  • Robust to outliers required
  • Quick prototyping without feature engineering

❌ DON'T USE PROPHET WHEN:
  • Short-term patterns (<1 year data)
  • Complex feature interactions needed
  • High-frequency trading (sub-daily)
  • Seasonality is weak or absent
"""

# ═══════════════════════════════════════════════════════════════════════
# PARAMETER TUNING
# ═══════════════════════════════════════════════════════════════════════

# Conservative (avoid overfitting)
model_conservative = ProphetModel(
    changepoint_prior_scale=0.001,  # Very rigid trend
    seasonality_prior_scale=0.01,  # Very rigid seasonality
)

# Moderate (default - balanced)
model_moderate = ProphetModel(
    changepoint_prior_scale=0.05, seasonality_prior_scale=10.0  # Balanced  # Balanced
)

# Aggressive (capture all patterns)
model_aggressive = ProphetModel(
    changepoint_prior_scale=0.5,  # Very flexible trend
    seasonality_prior_scale=10.0,  # Standard seasonality
)

# ═══════════════════════════════════════════════════════════════════════
# DASHBOARD INTEGRATION EXAMPLE
# ═══════════════════════════════════════════════════════════════════════

import streamlit as st

# In render_advanced_metrics() or similar function:

with st.expander("🔮 Prophet Seasonal Forecast", expanded=False):

    # Train model
    prophet_model = ProphetModel()
    prophet_model.train(data, target_col="Close")

    # Get forecast
    forecast = prophet_model.predict(periods=28)

    # Display forecast chart
    st.line_chart(forecast.set_index("ds")[["yhat", "yhat_lower", "yhat_upper"]])

    # Display metrics
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Mean Forecast", f"${forecast['yhat'].tail(28).mean():.2f}")
    with col2:
        st.metric(
            "Confidence Range",
            f"±${(forecast['yhat_upper'] - forecast['yhat_lower']).mean()/2:.2f}",
        )
    with col3:
        pct_change = (
            (forecast["yhat"].iloc[-1] - data["Close"].iloc[-1])
            / data["Close"].iloc[-1]
        ) * 100
        st.metric("28-Day Change", f"{pct_change:+.2f}%")

    # Display components
    st.subheader("Seasonal Decomposition")
    components = prophet_model.predict_components(periods=28)

    # Create component charts...

# ═══════════════════════════════════════════════════════════════════════
# MODEL COMPARISON
# ═══════════════════════════════════════════════════════════════════════

"""
| Feature              | Prophet      | LightGBM     | Direct Forecaster |
|---------------------|--------------|--------------|-------------------|
| Seasonality         | ✅ Excellent | ⚠️  Manual   | ⚠️  Manual        |
| Intervals           | ✅ Built-in  | ❌ No        | ❌ No             |
| Interpretability    | ✅ High      | ⚠️  Medium   | ⚠️  Medium        |
| Feature Engineering | ✅ Not needed| ❌ Required  | ❌ Required       |
| Extrapolation       | ⚠️  Limited  | ✅ Good      | ✅ Good           |
| Training Speed      | ⚠️  Slower   | ✅ Fast      | ⚠️  Medium        |
| Accuracy (Seasonal) | ✅ High      | ⚠️  Medium   | ⚠️  Medium        |
| Accuracy (Complex)  | ⚠️  Medium   | ✅ High      | ✅ High           |

RECOMMENDATION:
  • Use Prophet for seasonal data with clear patterns
  • Use LightGBM for complex feature interactions
  • Use Direct Forecaster for multi-horizon without error accumulation
  • Use Ensemble combining all three for best results
"""

# ═══════════════════════════════════════════════════════════════════════
# PERFORMANCE METRICS
# ═══════════════════════════════════════════════════════════════════════

"""
Training Time: ~1-3 seconds (677 samples)
Prediction Time: <1 second (28 days)
Memory Usage: ~50 MB

Typical Accuracy:
  MAPE: 5-15% (seasonal data)
  Directional Accuracy: 60-70%
  Interval Coverage: 95% (by design)
"""

# ═══════════════════════════════════════════════════════════════════════
# TROUBLESHOOTING
# ═══════════════════════════════════════════════════════════════════════

"""
ISSUE: Training too slow
FIX: Cache trained models in session state

ISSUE: Overfitting (erratic forecasts)
FIX: Reduce changepoint_prior_scale (try 0.001)

ISSUE: Underfitting (misses patterns)
FIX: Increase changepoint_prior_scale (try 0.5)

ISSUE: Missing seasonality
FIX: Ensure sufficient data (2+ cycles of seasonality)

ISSUE: Wide prediction intervals
FIX: Normal - this shows uncertainty. More data helps.
"""

# ═══════════════════════════════════════════════════════════════════════
# RESOURCES
# ═══════════════════════════════════════════════════════════════════════

"""
Prophet Documentation: https://facebook.github.io/prophet/
Paper: "Forecasting at Scale" (Taylor & Letham, 2018)
GitHub: https://github.com/facebook/prophet
Tutorial: https://facebook.github.io/prophet/docs/quick_start.html

Blueprint: Section 3.2 + 4.3 - Seasonal Forecasting
Status: ✅ COMPLETE
"""
