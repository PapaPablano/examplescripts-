# ML Overlays User Guide

This guide explains how to use the ML prediction overlays feature in the Trading Dashboard.

## Overview

The ML Overlays feature adds machine learning-powered predictions to your price charts, including:
- **Predicted Price Trend Lines**: ML model predictions of future price movements
- **Confidence Intervals**: Uncertainty bands around predictions
- **Ensemble Breakdown**: Visualization of how different models contribute to the final prediction

## Accessing ML Overlays

1. Open the **Trading Dashboard** (`unified_dashboard.py`)
2. Navigate to the **📊 Trading** page
3. Ensure ML models are loaded (check sidebar for model status)

## ML Prediction Overlay

### Enabling Predictions

1. In the sidebar, find the **🔮 ML Predictions** section
2. Check the **"Show ML Predictions"** checkbox
3. The prediction overlay will appear on the price chart

### Prediction Controls

**Prediction Horizon:**
- Controls how many future time steps to predict
- Range: 1-10 steps
- Default: 5 steps
- **Note**: Currently limited to 1-step ahead predictions (future enhancement)

**Confidence Level:**
- Controls the width of confidence interval bands
- Options: 90%, 95%, 99%
- Default: 95%
- Higher confidence = wider bands (more conservative)

### Understanding the Chart

**Prediction Line (Cyan Dashed):**
- Shows the ML model's predicted price
- Extends from the last known price into the future
- Color: Cyan (`#00FFFF`)

**Confidence Bands (Light Blue Shaded Area):**
- Shows the uncertainty range around the prediction
- Upper and lower bounds represent the confidence interval
- Opacity: 20% for subtle overlay
- Label: Shows confidence level (e.g., "95% CI")

### Interpreting Predictions

**Prediction Accuracy:**
- Predictions are probabilistic, not guaranteed
- Use confidence bands to understand uncertainty
- Higher confidence bands indicate more uncertainty

**Time Horizon:**
- Shorter horizons (1-2 steps) are generally more accurate
- Longer horizons have higher uncertainty
- Consider market volatility when interpreting predictions

## Ensemble Breakdown

### Viewing the Breakdown

The ensemble breakdown appears automatically below the chart when predictions are enabled and a prediction has been generated.

### Components

**Model Used:**
- Shows which model generated the prediction
- Options: XGBoost, Ensemble, Kaggle-Prophet Hybrid

**Confidence Score:**
- Overall confidence in the prediction
- Displayed as percentage (e.g., 75.5%)

**Signal:**
- Trading signal: BUY, SELL, or HOLD
- Based on predicted price movement

### Component Weights

**Bar Chart:**
- Horizontal bar chart showing relative weights
- Each component's contribution to the final prediction

**Pie Chart:**
- Visual breakdown of component contributions
- Percentage labels on each slice

**Components Available:**
- **XGBoost**: Gradient boosting model for price direction
- **ARIMA-GARCH**: Statistical time series model
- **BiLSTM**: Bidirectional LSTM neural network
- **Prophet**: Facebook's time series forecasting model
- **Transformer**: Attention-based sequence model

### Component Predictions

Shows individual predictions from each model component:
- Helps understand how different models contribute
- Useful for model comparison and debugging

### Confidence Breakdown

**Expanded Section:**
- Detailed confidence scores per component
- Bar chart visualization
- Component-level confidence metrics

### Component Metadata

**Expanded Section:**
- Descriptions of each component's role
- Model status (Loaded/Not Available)
- Training information

## Model Requirements

### Model Loading

1. Ensure model files are available:
   - Default: `./xgboost_tuned_model.pkl`
   - Or set `MODEL_PATH` environment variable

2. Models are loaded automatically on dashboard startup
3. Check sidebar for model status:
   - ✅ Models ready: Predictions available
   - ⚠️ Models unavailable: Predictions disabled

### Reloading Models

1. Click **"🔄 Reload ML Models"** in sidebar
2. Wait for reload to complete
3. Check status indicator

## Performance Considerations

### Caching
- Predictions are cached per symbol/timeframe combination
- Cache duration: 5 minutes (300 seconds)
- Prevents excessive recomputation

### Prediction Generation Time
- Typically 1-3 seconds
- Depends on model complexity
- Shows spinner during generation

### When Predictions Are Generated
- Automatically when data is loaded and predictions are enabled
- Regenerated when:
  - Symbol changes
  - Timeframe changes
  - Confidence level changes
  - Data is refreshed

## Troubleshooting

### Predictions Not Appearing

**Check Model Status:**
- Verify models are loaded (sidebar indicator)
- Reload models if needed
- Check model file path

**Check Data:**
- Ensure sufficient data is available (minimum 10 rows)
- Verify data quality (no excessive NaN values)

**Check Toggle:**
- Ensure "Show ML Predictions" is enabled
- Check if models are available (warning message if not)

### Prediction Errors

**Common Issues:**
- Insufficient data: Need at least 10 historical data points
- Model loading failed: Check model file exists
- Feature preparation failed: Check data quality

**Error Messages:**
- "ML predictions unavailable": Model not loaded or data insufficient
- "Prediction error": Check logs for details

### Performance Issues

**Slow Prediction Generation:**
- Normal for first prediction (model loading)
- Subsequent predictions are faster (cached)
- Reduce prediction horizon if too slow

**Dashboard Slowdown:**
- Disable predictions if not needed
- Reduce data lookback period
- Clear cache: Click "⚡" button in sidebar

## Best Practices

1. **Use Appropriate Confidence Levels**
   - 95% for general use
   - 99% for conservative decisions
   - 90% for active trading

2. **Combine with Technical Analysis**
   - Don't rely solely on ML predictions
   - Use with other indicators
   - Consider market context

3. **Understand Limitations**
   - Predictions are probabilistic
   - Past performance ≠ future results
   - Market conditions can change rapidly

4. **Monitor Model Performance**
   - Track prediction accuracy over time
   - Adjust confidence levels based on results
   - Review ensemble breakdown regularly

## Advanced Usage

### Debug Mode

**Access Debug Information:**
1. Expand "🔧 DEBUG: Data Diagnostics" section
2. Review feature engineering details
3. Check data quality metrics

### Custom Confidence Levels

**For Advanced Users:**
- Edit `ml_prediction_service.py` to add custom levels
- Modify `confidence_level` parameter
- Rebuild dashboard

### Model Selection

**Using Different Models:**
- Models are selected automatically based on availability
- Priority: Kaggle-Prophet Hybrid > Ensemble > XGBoost
- Model selection is automatic (no user control needed)

## Technical Details

### Prediction Method

**Current Implementation:**
- Single-step ahead prediction
- Uses `predict_with_confidence()` function
- Bootstrap method for confidence intervals (50 iterations)

**Future Enhancements:**
- Multi-step ahead forecasting
- Recursive prediction chains
- Ensemble averaging across horizons

### Data Requirements

**Minimum Data:**
- 10 historical candles
- Complete OHLCV data
- Engineered features available

**Feature Engineering:**
- Automatic feature preparation
- NaN handling (forward fill, median, zero fill)
- OHLCV column removal for model input

## Additional Resources

- [Model Manager Documentation](../technical/model_manager.md)
- [Feature Engineering Guide](../technical/feature_engineering.md)
- [CI/CD Setup Guide](../deployment/CI_CD_SETUP.md)
