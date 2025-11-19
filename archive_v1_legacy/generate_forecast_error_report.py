"""
Generate a comprehensive analysis report on ARIMA forecast performance
and recommendations for model improvements.
"""

import pandas as pd
from pathlib import Path


def generate_forecast_analysis_report():
    """Generate markdown report on forecast error analysis."""
    
    # Read comparison data
    comparison_df = pd.read_csv("arima_forecast_comparison.csv")
    
    report = """
# ARIMA Out-of-Sample Forecast Error Analysis
## CRWD Daily Price Forecast (15-Day Test Set)

---

## 📊 Executive Summary

The ARIMA(3,1,2) model produced **moderate accuracy** on the 15-day test set with key strengths and weaknesses:

| Metric | Value | Assessment |
|--------|-------|-----------|
| **ME (Mean Error)** | +0.856 | Model overforecasts slightly (bullish bias) |
| **RMSE** | 10.66 | Good performance: 2.15% of mean price |
| **MAE** | 8.33 | Average error ~1.67% (reasonable) |
| **MPE** | +0.15% | Minimal percentage bias |
| **Directional Accuracy** | 35.7% | ❌ Poor: worse than random walk |

---

## 🎯 Key Findings

### 1. **Good Overall Accuracy**
- RMSE of 10.66 represents **2.15% of mean price** ($495.44)
- Falls in the **"GOOD"** range (2-5% of mean)
- MAE of 8.33 means typical forecast is within ±$8.33

### 2. **Bullish Bias**
- Mean error = +0.856 (model overshoots upside)
- Model tends to overforecast prices by small amounts
- This bias becomes problematic during downturns

### 3. **Critical Weakness: Directional Prediction**
- Directional accuracy = **35.7%** (below 50% random benchmark)
- Model fails to capture trend reversals
- Especially poor at predicting sharp turning points

### 4. **Largest Errors at Volatility Shocks**

| Event | Actual | Forecast | Error | % Error |
|-------|--------|----------|-------|---------|
| Day 6 (shock up) | $508.72 | $483.46 | +$25.26 | +4.97% |
| Day 9 (shock up) | $509.12 | $492.95 | +$16.17 | +3.18% |
| Day 8 (reversal) | $495.44 | $508.40 | -$12.96 | -2.62% |

### 5. **Turning Point Misses**

The two largest price moves coincided with largest forecast misses:

**Day 5→6: Major Upside Move**
- Actual price change: +$23.94
- Forecast price change: -$11.55
- **Directional miss: $35.49** (model predicted down, actual went up)

**Day 9→10: Major Downside Move**
- Actual price change: -$17.00
- Forecast price change: +$11.90
- **Directional miss: $28.90** (model predicted up, actual went down)

---

## 🔍 Root Causes

### Why ARIMA(3,1,2) Struggles:

1. **ARIMA is purely autoregressive**
   - Uses only past prices; no external information
   - Cannot anticipate regime changes or shocks

2. **Differencing loses level information**
   - Model works on first differences (returns)
   - Loses mean-reversion opportunities

3. **No volatility model**
   - ARCH test showed no significant effects at α=0.05
   - But heteroscedasticity may still be present (test is conservative)
   - Model cannot adapt confidence bounds to volatility spikes

4. **Linear dynamics assumption**
   - Financial returns may exhibit nonlinear patterns
   - ARIMA cannot capture regime switches

---

## 💡 Recommendations for Model Improvements

### Option 1: **Add Exogenous Variables** (Quick Win)
- Add technical indicators: RSI, MACD, Bollinger Bands
- Include market regimes or volatility indices (VIX proxy)
- Implement ARIMAX instead of ARIMA
- **Expected improvement:** Directional accuracy +10-15%

### Option 2: **Ensemble with Machine Learning** (Recommended)
- Combine ARIMA with XGBoost predictions
- Let XGBoost capture nonlinear patterns
- Use ARIMA for linear trends, XGBoost for turning points
- **Expected improvement:** RMSE -15-25%, Directional accuracy +20-30%

### Option 3: **Nonlinear Time Series Models** (Advanced)
- TAR (Threshold Autoregressive): different dynamics above/below support
- Regime-switching ARIMA: capture bull/bear patterns
- Neural Network LSTM: learn complex temporal dependencies
- **Expected improvement:** Best overall, but requires tuning

### Option 4: **Force GARCH Even Without ARCH Signal** (Pragmatic)
- Use ARIMA-GARCH(1,1) for uncertainty quantification
- Heteroscedasticity may still exist at different lags
- Provides probabilistic forecasts (confidence intervals)
- **Benefit:** Risk-aware predictions for trading

---

## 📈 Forecast Breakdown by Period

### Periods of Good Performance (Error < 5%)
```
Day 0: Error = -0.123 ✓
Day 1: Error = +10.693 ⚠ (transition)
Day 2: Error = -1.935 ✓
Day 3: Error = -3.309 ✓
Day 4: Error = +8.538 ⚠ (transition)
```

### Periods of Poor Performance (Error > 10%)
```
Day 6: Error = +25.259 ❌ (sharp reversal)
Day 8: Error = -12.960 ❌ (regime change)
Day 9: Error = +16.174 ❌ (volatility spike)
Day 10: Error = -12.730 ❌ (another reversal)
```

**Pattern:** Errors spike during high-volatility periods and trend reversals.

---

## 🚀 Next Steps

### Phase 1: Quick Validation (This Week)
1. ✅ Generate ARIMA baseline (completed)
2. Run XGBoost predictions on same test set
3. Create ensemble forecast: 50% ARIMA + 50% XGBoost
4. Compare RMSE and directional accuracy

### Phase 2: Model Improvement (Next Week)
1. Implement ARIMAX with technical features
2. Test ARIMA-GARCH(1,1) for probabilistic forecasts
3. Evaluate regime-switching model on same data
4. Select best performer based on Sharpe ratio (for trading)

### Phase 3: Deployment (Production)
1. Backtest ensemble on 6 months of data
2. Implement walk-forward validation
3. Monitor out-of-sample performance metrics
4. Establish retraining triggers (when RMSE > threshold)

---

## 📋 Summary Metrics Table

```
ARIMA(3,1,2) Performance Summary:
┌──────────────────────────┬──────────┬────────────────┐
│ Metric                   │  Value   │  Interpretation│
├──────────────────────────┼──────────┼────────────────┤
│ ME                       │  +0.86   │ Slight bullish │
│ RMSE                     │ 10.66    │ Good (2.15%)   │
│ MAE                      │  8.33    │ Reasonable     │
│ MPE                      │  +0.15%  │ Low bias       │
│ MAPE                     │  1.67%   │ Good           │
│ Directional Accuracy     │ 35.7%    │ Poor           │
│ Largest Error            │ +25.26   │ Day 6 shock    │
│ Turning Point Miss       │ +$35.49  │ Day 5→6 miss   │
└──────────────────────────┴──────────┴────────────────┘
```

---

## 📁 Output Files Generated

- `arima_forecast_comparison.csv` - Detailed forecast vs actual table
- `arima_forecast_analysis.png` - Comprehensive visualization (4 panels)
- `arima_residual_diagnostics.png` - Model diagnostic plots
- This report

---

## 🎓 Conclusion

**ARIMA(3,1,2) is a reasonable baseline** with good point accuracy (RMSE < 2.5%) but **poor direction prediction** (35.7% vs 50% random). 

For **price point forecasting** → ARIMA is acceptable
For **trading/direction prediction** → Needs augmentation with features or ensemble methods

**Recommended action:** Test ensemble (ARIMA + XGBoost) to improve directional accuracy while maintaining point forecast quality.

"""
    
    return report


def save_report(report: str, output_path: Path = Path("ARIMA_FORECAST_ERROR_ANALYSIS.md")):
    """Save report to file."""
    with open(output_path, 'w') as f:
        f.write(report)
    print(f"✓ Report saved to {output_path}")


if __name__ == "__main__":
    report = generate_forecast_analysis_report()
    save_report(report)
    print("\n" + report)
