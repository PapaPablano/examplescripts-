# Quick Reference: Study Protocol Usage

## 🚀 Quick Start

### Run Full Protocol on Your Data
```python
from arima_garch_study_protocol import ARIMAGARCHStudyProtocol
import pandas as pd

# Load prices
prices = pd.read_csv("CRWD_daily.csv")["close"]
train = prices[:-15]
test = prices[-15:]

# Run protocol
p = ARIMAGARCHStudyProtocol()
adf = p.step1_adf_test(train)
if not adf['is_stationary']: p.step2_differencing()
order = p.step3_arima_order_selection()
res_tests = p.step4_fit_arima_and_test_residuals(order)
arch = p.step5_arch_test(res_tests['residuals'])

if arch['arch_effects']:
    garch_order = p.step6_garch_order_selection()
    p.step7_fit_arima_garch(order, garch_order)
    p.step8_final_residual_diagnostics()
    results = p.step9_forecast_and_evaluate(test, horizon=len(test))
    
    # Get study metrics
    print(f"ME: {results['me']:.6f}")
    print(f"RMSE: {results['rmse']:.6f}")
    print(f"MAE: {results['mae']:.6f}")
    print(f"MPE: {results['mpe']:.4f}%")
```

## 📊 Study Metrics vs Your Metrics

**Study Uses (NEW):**
- ME (Mean Error) ✓
- RMSE (Root Mean Squared Error) ✓
- MAE (Mean Absolute Error) ✓
- MPE (Mean Percentage Error) ✓

**Your Pipeline Used (OLD):**
- MAPE (Mean Absolute Percentage Error) ✗
- RMSE ✓
- MAE ✓

**Key Difference:** MPE is *signed* (can be negative), MAPE is *unsigned* (always positive).

## 🔍 Interpretation Guide

| Metric | What It Means | Range | Good Is |
|--------|--------------|-------|---------|
| **ME** | Bias | ±∞ | Close to 0 |
| **RMSE** | Avg error (penalizes large errors) | [0, ∞) | Small |
| **MAE** | Avg absolute error | [0, ∞) | Small |
| **MPE** | Avg % error (can be ±) | ±∞ | Close to 0 |

## 🎯 When to Use Each

- **ME**: Detect systematic bias in your forecasts
- **RMSE**: Compare against other models (penalizes outliers)
- **MAE**: Robust error measure (resistant to outliers)
- **MPE**: Compare forecasts on different price scales

## 📈 Example: Reading Study Output

```
=== Step 1: ADF Stationarity Test ===
ADF Test Statistic: -2.456789
P-value: 0.123456
Critical Values: {'1%': -3.456, '5%': -2.876, '10%': -2.575}
Conclusion: Non-stationary (p >= 0.05)
→ Need differencing

=== Step 2: Differencing for Stationarity ===
d=0: Non-stationary (p=0.123456), applying difference...
d=1: Achieved stationarity after 1 difference(s)
ADF p-value: 0.012345
→ d=1 selected

=== Step 3: ARIMA Order Selection (AIC Criterion) ===
Top 5 models by AIC:
  p  d  q      AIC
  1  1  1  12345.67
  2  1  1  12346.78
  1  1  2  12347.89
...
Best ARIMA order: (1, 1, 1)
AIC: 12345.67
→ Will use ARIMA(1,1,1)

=== Step 5: ARCH Effect Test (ARCH-LM) ===
ARCH-LM Test Statistic: 15.4321
P-value: 0.000123
ARCH effects detected: True
✓ Conditional heteroscedasticity present; GARCH model warranted
→ Will fit GARCH

=== Step 9: Forecast and Error Evaluation ===
Forecast Accuracy Metrics:
  ME (Mean Error):              -0.123456
  RMSE (Root Mean Squared Error): 1.234567
  MAE (Mean Absolute Error):    0.987654
  MPE (Mean Percentage Error):  -0.543210%
→ Systematic slight underestimation, typical error ~1.23 price units
```

## 💻 Integration Options

### Option A: Standalone Script
```python
python arima_garch_study_protocol.py  # Runs on CRWD_daily.csv
```

### Option B: Within Your Pipeline
```python
from option_analysis.pipeline import OptionAnalysisPipeline
from arima_garch_study_protocol import ARIMAGARCHStudyProtocol

# Get your pipeline results
result = pipeline.run()

# Validate with study protocol
protocol = ARIMAGARCHStudyProtocol()
# ... run steps
```

### Option C: Compute Study Metrics on Predictions
```python
from xgboost_baseline import compute_study_metrics

preds = pd.read_csv("predictions.csv")
metrics = compute_study_metrics(preds)

print(f"Study Metrics:\n{metrics}")
```

## 📁 Files Generated

When you run the full protocol, these files are created:

| File | Content |
|------|---------|
| `arima_residual_diagnostics.png` | QQ plot, ACF, PACF, residuals |
| `arima_garch_study_results.csv` | Forecast comparison table |
| `study_report.txt` | Text summary of all results |

## 🛠️ Configuration

### Change Significance Level
```python
protocol = ARIMAGARCHStudyProtocol(significance_level=0.10)  # Default is 0.05
```

### Adjust Search Ranges
```python
# In step3_arima_order_selection:
protocol.step3_arima_order_selection(
    p_range=range(0, 3),   # Test p = 0,1,2
    q_range=range(0, 3)    # Test q = 0,1,2
)

# In step6_garch_order_selection:
protocol.step6_garch_order_selection(
    p_range=range(1, 4),   # Test p = 1,2,3
    q_range=range(1, 4)    # Test q = 1,2,3
)
```

### Change Forecast Horizon
```python
results = protocol.step9_forecast_and_evaluate(
    test_data=test,
    horizon=20  # Forecast 20 steps ahead (instead of len(test))
)
```

## ✅ Checklist: Before Running

- [ ] Data has at least 150 observations
- [ ] Data is time-sorted
- [ ] No huge gaps in timestamps
- [ ] Close prices are numeric (no text)
- [ ] CSV file path is correct

## ❌ Troubleshooting

**Error: "ARCH effects not detected"**
→ Your data doesn't have conditional heteroscedasticity; skip GARCH (auto-handled)

**Error: "Could not achieve stationarity"**
→ Your series is extremely non-stationary; may need higher differencing or log transformation

**Error: "No convergence in GARCH"**
→ Try simpler models (1,1) or looser constraints; check data quality

**Error: "All NaN or Inf in forecast"**
→ Check for data issues (zero prices, extreme values); filter them first

## 📚 Study Reference

Original study metrics:
- **ME**: Measures systematic bias
- **RMSE**: Overall forecast error
- **MAE**: Robust to outliers
- **MPE**: Percentage error (signed)

Not used in study but shown for reference:
- **MAPE**: Absolute percentage error (your pipeline)

## 🔗 Related Files in Your Project

- `src/option_analysis/forecasting.py` - Your existing GARCH implementation
- `xgboost_baseline.py` - Now includes `compute_study_metrics()`
- `tests/test_forecasting.py` - Already validates GARCH fitting
- `README.md` - Project documentation

## 💡 Tips

1. **Always check ADF result first** - Tells you if differencing is needed
2. **Lower AIC is better** - But avoid overfitting with too complex models
3. **GARCH(1,1) is standard** - Study uses this unless AIC clearly better
4. **Check residual diagnostics** - Should be white noise after fitting
5. **MPE vs MAPE** - MPE can be negative, useful for detecting bias

---

**Questions?** Check `ARIMA_GARCH_STUDY_INTEGRATION.md` for full documentation.
