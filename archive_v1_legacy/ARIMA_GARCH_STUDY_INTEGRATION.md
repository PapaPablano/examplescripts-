# ARIMA-GARCH Study Protocol Integration

## Overview
This document describes the integration of the ARIMA-GARCH study protocol into your ML analysis platform. The implementation follows the exact 9-step methodology from the stock price prediction study.

## Files Created/Modified

### 1. **arima_garch_study_protocol.py** (NEW)
Core implementation of the study's 9-step workflow.

**Key Classes:**
- `ARIMAGARCHStudyProtocol`: Orchestrates the entire workflow

**Method Sequence:**
1. `step1_adf_test()` - Augmented Dickey-Fuller stationarity test
2. `step2_differencing()` - Apply differencing if non-stationary
3. `step3_arima_order_selection()` - AIC-based ARIMA order selection
4. `step4_fit_arima_and_test_residuals()` - Fit ARIMA & test residuals (Ljung-Box, Jarque-Bera)
5. `step5_arch_test()` - ARCH-LM test for heteroscedasticity
6. `step6_garch_order_selection()` - AIC-based GARCH order selection
7. `step7_fit_arima_garch()` - Fit combined ARIMA-GARCH model
8. `step8_final_residual_diagnostics()` - Test standardized residuals
9. `step9_forecast_and_evaluate()` - Generate forecasts & compute study metrics

**Usage:**
```python
from arima_garch_study_protocol import ARIMAGARCHStudyProtocol

protocol = ARIMAGARCHStudyProtocol(significance_level=0.05)

# Run full protocol
adf_result = protocol.step1_adf_test(train_prices)
# ... steps 2-9
results = protocol.step9_forecast_and_evaluate(test_prices, horizon=15)

# Results include: ME, RMSE, MAE, MPE
print(f"ME: {results['me']:.6f}")
print(f"RMSE: {results['rmse']:.6f}")
print(f"MAE: {results['mae']:.6f}")
print(f"MPE: {results['mpe']:.4f}%")
```

### 2. **study_diagnostics_report.py** (NEW)
Generates formatted diagnostic reports matching study output format.

**Key Function:**
- `generate_study_report()` - Creates comprehensive ADF/ARIMA/ARCH/GARCH/forecast report

**Usage:**
```python
from study_diagnostics_report import generate_study_report

generate_study_report(
    adf_result=adf_result,
    arima_order=(1, 1, 1),
    arch_result=arch_result,
    garch_order=(1, 1),
    forecast_metrics=results,
    output_path="study_report.txt"
)
```

### 3. **xgboost_baseline.py** (MODIFIED)
Added new `compute_study_metrics()` function alongside existing `compute_metrics()`.

**New Function:**
```python
def compute_study_metrics(predictions: pd.DataFrame) -> dict[str, float]:
    """
    Compute study metrics: ME, RMSE, MAE, MPE
    (not MAPE which was used before)
    """
```

**Returns:**
- `ME`: Mean Error (bias indicator)
- `RMSE`: Root Mean Squared Error
- `MAE`: Mean Absolute Error
- `MPE`: Mean Percentage Error (signed, not absolute)
- `MAPE`: For reference only (not used in study)

## Key Differences from Your Current Implementation

| Aspect | Your Pipeline | Study Protocol |
|--------|---------------|----------------|
| **Data Input** | Returns, technical indicators | Prices only (converts to returns internally) |
| **Stationarity Test** | Implicit in GARCH | Explicit ADF test (Step 1) |
| **Model Selection** | Custom logic | AIC-based grid search |
| **Model Orders** | Dynamic/tuned | (p,d,q) for ARIMA, (p,q) for GARCH |
| **Residual Tests** | Ljung-Box only | Ljung-Box + Jarque-Bera + ARCH-LM |
| **GARCH Triggered** | Always fitted | Only if ARCH-LM p < 0.05 |
| **Test Split** | Walk-forward | Fixed: last 15 days |
| **Metrics** | MAPE, RMSE | ME, RMSE, MAE, MPE (study standard) |
| **Diagnostics** | Dashboard plots | QQ plots, ACF, PACF, report files |

## Integration with Your Existing Code

### Option 1: Run Study Protocol Standalone
```python
from arima_garch_study_protocol import run_study_protocol_example

# Loads CRWD_daily.csv, runs 9-step protocol
run_study_protocol_example()
```

### Option 2: Integrate with OptionAnalysisPipeline
```python
from arima_garch_study_protocol import ARIMAGARCHStudyProtocol
from option_analysis.pipeline import OptionAnalysisPipeline

# Your existing pipeline
result = pipeline.run()

# Add study protocol validation
protocol = ARIMAGARCHStudyProtocol()
adf_result = protocol.step1_adf_test(training_prices)
# ... continue through step 9
```

### Option 3: Add Study Metrics to XGBoost Evaluation
```python
from xgboost_baseline import compute_study_metrics

predictions_df = pd.read_csv("predictions.csv")
study_metrics = compute_study_metrics(predictions_df)

print(f"Study Metrics:")
print(f"  ME:   {study_metrics['ME']:.6f}")
print(f"  RMSE: {study_metrics['RMSE']:.6f}")
print(f"  MAE:  {study_metrics['MAE']:.6f}")
print(f"  MPE:  {study_metrics['MPE']:.4f}%")
```

## Configuration

### Significance Level
```python
protocol = ARIMAGARCHStudyProtocol(significance_level=0.05)
```

### Model Search Ranges
```python
# In step3_arima_order_selection()
p_range = range(0, 4)  # AR orders 0-3
q_range = range(0, 4)  # MA orders 0-3

# In step6_garch_order_selection()
p_range = range(1, 3)  # GARCH p = 1-2
q_range = range(1, 3)  # GARCH q = 1-2
```

### Test Horizon
```python
results = protocol.step9_forecast_and_evaluate(test_data, horizon=15)
```

## Outputs Generated

### Console Output
- ADF test results & stationarity conclusion
- ARIMA order selection with AIC rankings
- Residual diagnostic test results
- ARCH effect test outcome
- GARCH order selection
- Final forecast accuracy metrics

### Files Generated
1. `arima_residual_diagnostics.png` - QQ, ACF, PACF, residual plots
2. `arima_garch_study_results.csv` - Forecast vs actual comparison
3. `study_report.txt` - Formatted diagnostic report

## Study Metrics Interpretation

### ME (Mean Error)
- Positive: Systematic underestimation
- Negative: Systematic overestimation
- Closer to 0: Less biased

### RMSE (Root Mean Squared Error)
- Penalizes larger errors more heavily
- Same units as target variable
- Useful for comparing forecasts

### MAE (Mean Absolute Error)
- Average absolute deviation
- Same units as target variable
- More robust to outliers than RMSE

### MPE (Mean Percentage Error)
- Signed percentage error
- Can be positive or negative
- Scaled to percentage terms
- Better for comparing across different price levels

## Example Workflow

```python
# 1. Load data
prices = pd.read_csv("CRWD_daily.csv")["close"]
train = prices.iloc[:-15]
test = prices.iloc[-15:]

# 2. Initialize protocol
protocol = ARIMAGARCHStudyProtocol(significance_level=0.05)

# 3. Run 9-step workflow
adf_result = protocol.step1_adf_test(train)

if not adf_result['is_stationary']:
    protocol.step2_differencing()

arima_order = protocol.step3_arima_order_selection()
residual_tests = protocol.step4_fit_arima_and_test_residuals(arima_order)
arch_result = protocol.step5_arch_test(residual_tests['residuals'])

if arch_result['arch_effects']:
    garch_order = protocol.step6_garch_order_selection()
    protocol.step7_fit_arima_garch(arima_order, garch_order)
    protocol.step8_final_residual_diagnostics()
    results = protocol.step9_forecast_and_evaluate(test, horizon=len(test))
    
    # 4. Generate report
    from study_diagnostics_report import generate_study_report
    generate_study_report(
        adf_result, arima_order, arch_result, garch_order, results
    )
    
    # 5. Use study metrics
    print(f"Final ME:   {results['me']:.6f}")
    print(f"Final RMSE: {results['rmse']:.6f}")
    print(f"Final MAE:  {results['mae']:.6f}")
    print(f"Final MPE:  {results['mpe']:.4f}%")
```

## Testing the Integration

Run the protocol on your data:
```bash
cd /Users/ericpeterson/ml_analysis_platform
python -c "from arima_garch_study_protocol import run_study_protocol_example; run_study_protocol_example()"
```

Verify metrics computation:
```bash
python xgboost_baseline.py predictions.csv
```

## Notes & Considerations

1. **Data Requirements**: Minimum 150 observations recommended for ARIMA fitting
2. **Missing Values**: Automatically handled via `dropna()`
3. **Stationarity**: Series must be stationary or differenced to stationarity
4. **GARCH Conditioning**: Only fitted if ARCH effects detected (automatic)
5. **Plot Generation**: Diagnostic plots saved to PNG (requires matplotlib)
6. **Warnings**: Suppressed for cleaner output; check individual step results
7. **Python Version**: Requires Python 3.10+ (from __future__ imports)

## Dependencies

Ensure these packages are installed:
- `arch` (GARCH fitting)
- `statsmodels` (ARIMA, diagnostic tests)
- `pandas`, `numpy`
- `matplotlib` (diagnostic plots)
- `scipy` (statistical tests)
- `scikit-learn` (existing XGBoost baseline)

All are already in your `requirements.txt` or managed by the virtual environment.
