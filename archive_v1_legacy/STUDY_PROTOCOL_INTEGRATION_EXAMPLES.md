# Integration Example: Using Study Protocol with test_optimizer_script.py

This document shows how to use the ARIMA-GARCH study protocol alongside (or instead of) the existing test_optimizer_script.

## 📋 Background

Your existing `test_optimizer_script.py` runs `ARIMAGARCHOptimizer` which:
- Uses walk-forward validation
- Computes MAPE, RMSE, MAE
- Tests multiple ARIMA-GARCH orders
- Outputs CSV with ranked models

The new `arima_garch_study_protocol.py` runs the study's exact methodology:
- Uses fixed train/test split (last 15 days)
- Explicit ADF test before modeling
- Conditional GARCH fitting
- Computes ME, RMSE, MAE, MPE
- Generates diagnostic plots & reports

## 🔄 Option 1: Run Both in Sequence

Create a new script `compare_optimizer_vs_study.py`:

```python
"""Compare optimizer and study protocol results."""

from pathlib import Path
import pandas as pd
from arima_garch_study_protocol import ARIMAGARCHStudyProtocol
from study_diagnostics_report import generate_study_report
from test_optimizer_script import run_optimizer, load_price_series
from xgboost_baseline import compute_study_metrics


def run_comparison(csv_path: Path = Path("CRWD_daily.csv")) -> None:
    """Run both approaches and compare results."""
    
    print("\n" + "="*80)
    print("COMPARING OPTIMIZER vs STUDY PROTOCOL")
    print("="*80)
    
    # ========== OPTION 1: Your Existing Optimizer ==========
    print("\n[1/2] Running YOUR OPTIMIZER (walk-forward validation)...")
    print("-" * 80)
    
    try:
        # Your existing optimizer
        optimizer_results = run_optimizer(csv_path, Path("optimizer_results.csv"))
        print(f"✓ Optimizer complete")
        print(f"  Output: optimizer_results.csv")
        
        if optimizer_results and 'mae' in optimizer_results:
            print(f"  MAE: {optimizer_results['mae']:.6f}")
            print(f"  RMSE: {optimizer_results['rmse']:.6f}")
            print(f"  MAPE: {optimizer_results['mape']:.4f}%")
    except Exception as e:
        print(f"✗ Optimizer failed: {e}")
        optimizer_results = None
    
    # ========== OPTION 2: Study Protocol ==========
    print("\n[2/2] Running STUDY PROTOCOL (fixed train/test)...")
    print("-" * 80)
    
    try:
        # Load data
        prices = load_price_series(csv_path)
        
        # Split: last 15 days for test (study standard)
        test_size = 15
        train = prices.iloc[:-test_size]
        test = prices.iloc[-test_size:]
        
        print(f"Training set: {len(train)} observations")
        print(f"Test set: {len(test)} observations")
        
        # Run protocol
        protocol = ARIMAGARCHStudyProtocol(significance_level=0.05)
        
        # Step 1: ADF test
        print("\nStep 1: Testing stationarity...")
        adf_result = protocol.step1_adf_test(train)
        
        # Step 2: Differencing if needed
        if not adf_result['is_stationary']:
            print("\nStep 2: Applying differencing...")
            protocol.step2_differencing(max_diff=2)
        else:
            protocol.stationary_series = train
            protocol.difference_order = 0
        
        # Step 3: ARIMA order selection
        print("\nStep 3: Selecting ARIMA order...")
        arima_order = protocol.step3_arima_order_selection(
            p_range=range(0, 4),
            q_range=range(0, 4)
        )
        
        # Step 4: ARIMA fitting & residual tests
        print("\nStep 4: Fitting ARIMA and testing residuals...")
        residual_tests = protocol.step4_fit_arima_and_test_residuals(arima_order)
        
        # Step 5: ARCH test
        print("\nStep 5: Testing for ARCH effects...")
        arch_result = protocol.step5_arch_test(residual_tests['residuals'])
        
        study_results = {}
        
        if arch_result['arch_effects']:
            # Step 6: GARCH order selection
            print("\nStep 6: Selecting GARCH order...")
            garch_order = protocol.step6_garch_order_selection(
                p_range=range(1, 3),
                q_range=range(1, 3)
            )
            
            # Step 7: ARIMA-GARCH fitting
            print("\nStep 7: Fitting ARIMA-GARCH model...")
            protocol.step7_fit_arima_garch(arima_order, garch_order)
            
            # Step 8: Final diagnostics
            print("\nStep 8: Final residual diagnostics...")
            final_diag = protocol.step8_final_residual_diagnostics()
            
            # Step 9: Forecast & evaluate
            print("\nStep 9: Forecasting and evaluating...")
            study_results = protocol.step9_forecast_and_evaluate(
                test_data=test,
                horizon=len(test)
            )
            
            # Generate report
            print("\nGenerating diagnostic report...")
            generate_study_report(
                adf_result=adf_result,
                arima_order=arima_order,
                arch_result=arch_result,
                garch_order=garch_order,
                forecast_metrics=study_results,
                output_path="study_report.txt"
            )
            
            print(f"✓ Study protocol complete")
            print(f"  ARIMA Order: {arima_order}")
            print(f"  GARCH Order: {garch_order}")
            print(f"  ME: {study_results['me']:.6f}")
            print(f"  RMSE: {study_results['rmse']:.6f}")
            print(f"  MAE: {study_results['mae']:.6f}")
            print(f"  MPE: {study_results['mpe']:.4f}%")
        
        else:
            print("✗ No ARCH effects detected; GARCH not warranted")
            study_results = None
    
    except Exception as e:
        print(f"✗ Study protocol failed: {e}")
        import traceback
        traceback.print_exc()
        study_results = None
    
    # ========== COMPARISON ==========
    print("\n" + "="*80)
    print("COMPARISON SUMMARY")
    print("="*80)
    
    comparison_data = {
        'Approach': ['Your Optimizer', 'Study Protocol'],
        'Method': ['Walk-forward validation', 'Fixed train/test (last 15)'],
        'MAE': [
            optimizer_results.get('mae', 'N/A') if optimizer_results else 'Failed',
            study_results.get('mae', 'N/A') if study_results else 'Failed'
        ],
        'RMSE': [
            optimizer_results.get('rmse', 'N/A') if optimizer_results else 'Failed',
            study_results.get('rmse', 'N/A') if study_results else 'Failed'
        ],
        'Error Metric': [
            'MAPE' if optimizer_results else 'N/A',
            'MPE' if study_results else 'N/A'
        ]
    }
    
    comparison_df = pd.DataFrame(comparison_data)
    print(comparison_df.to_string(index=False))
    
    # Save comparison
    comparison_df.to_csv("protocol_comparison.csv", index=False)
    print(f"\n✓ Comparison saved to protocol_comparison.csv")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Compare optimizer and study protocol")
    parser.add_argument(
        "--csv-path",
        type=Path,
        default=Path("CRWD_daily.csv"),
        help="Path to price CSV"
    )
    
    args = parser.parse_args()
    run_comparison(args.csv_path)
```

**Run it:**
```bash
python compare_optimizer_vs_study.py --csv-path CRWD_daily.csv
```

## 🔄 Option 2: Add Study Protocol to test_optimizer_script.py

Add this function to the end of `test_optimizer_script.py`:

```python
def run_study_protocol_on_same_data(csv_path: Path) -> dict:
    """
    Run study protocol using same data as optimizer.
    Useful for validation and metric comparison.
    """
    from arima_garch_study_protocol import ARIMAGARCHStudyProtocol
    
    prices = load_price_series(csv_path)
    
    # Use last 15 days as test (study standard)
    test_size = 15
    train = prices.iloc[:-test_size]
    test = prices.iloc[-test_size:]
    
    print(f"\n{'='*80}")
    print("RUNNING STUDY PROTOCOL FOR COMPARISON")
    print(f"{'='*80}")
    
    protocol = ARIMAGARCHStudyProtocol()
    
    # Run all 9 steps
    adf = protocol.step1_adf_test(train)
    
    if not adf['is_stationary']:
        protocol.step2_differencing()
    else:
        protocol.stationary_series = train
        protocol.difference_order = 0
    
    arima_order = protocol.step3_arima_order_selection()
    res_tests = protocol.step4_fit_arima_and_test_residuals(arima_order)
    arch = protocol.step5_arch_test(res_tests['residuals'])
    
    results = {}
    if arch['arch_effects']:
        garch_order = protocol.step6_garch_order_selection()
        protocol.step7_fit_arima_garch(arima_order, garch_order)
        protocol.step8_final_residual_diagnostics()
        results = protocol.step9_forecast_and_evaluate(test, horizon=len(test))
        
        print(f"\n{'='*60}")
        print("STUDY PROTOCOL RESULTS (ME, RMSE, MAE, MPE)")
        print(f"{'='*60}")
        print(f"ME:   {results['me']:.6f}")
        print(f"RMSE: {results['rmse']:.6f}")
        print(f"MAE:  {results['mae']:.6f}")
        print(f"MPE:  {results['mpe']:.4f}%")
    else:
        print("No ARCH effects detected; GARCH not warranted")
    
    return results


# Add to main():
if __name__ == "__main__":
    args = parse_args()
    # ... existing optimizer code ...
    
    # NEW: Also run study protocol
    if args.also_run_study:  # Add this argument
        study_results = run_study_protocol_on_same_data(args.csv_path)
```

Then add argument:
```python
parser.add_argument(
    "--also-run-study",
    action="store_true",
    help="Also run study protocol for comparison"
)
```

**Use it:**
```bash
python test_optimizer_script.py --csv-path CRWD_daily.csv --also-run-study
```

## 📊 Option 3: Study Metrics on Optimizer Output

Convert optimizer's CSV output to study metrics:

```python
"""Convert optimizer predictions to study metrics."""

from pathlib import Path
import pandas as pd
from xgboost_baseline import compute_study_metrics

# Optimizer produced optimizer_results.csv
optimizer_preds = pd.read_csv("optimizer_results.csv")

# Ensure columns are correct
if 'target' in optimizer_preds.columns and 'prediction' in optimizer_preds.columns:
    # Compute study metrics on optimizer's predictions
    metrics = compute_study_metrics(optimizer_preds)
    
    print("Optimizer Results Converted to Study Metrics:")
    print(f"  ME:   {metrics['ME']:.6f}")
    print(f"  RMSE: {metrics['RMSE']:.6f}")
    print(f"  MAE:  {metrics['MAE']:.6f}")
    print(f"  MPE:  {metrics['MPE']:.4f}%")
else:
    print("Optimizer output must have 'target' and 'prediction' columns")
```

## 🎯 Decision: Which Approach to Use?

| Use Case | Recommendation |
|----------|-----------------|
| Validate study methodology | **Study Protocol** (exact methodology) |
| Production forecasting | **Your Optimizer** (walk-forward, robust) |
| Research/Publication | **Study Protocol** (matches cited paper) |
| Model comparison | **Both** (see Option 1 - compare approach) |
| Metric compatibility | **Study metrics** (compute_study_metrics on any) |
| Fast iteration | **Optimizer** (already tuned, fewer steps) |

## 📈 Key Differences in Results

**Your Optimizer might show better metrics because:**
- Walk-forward validation uses more data for training in each fold
- Adaptive model selection for each fold
- GARCH fitted on each fold (more diverse GARCH orders tested)

**Study Protocol shows study-standard results because:**
- Fixed train/test split (academic standard)
- Single model fitted once on full training set
- Simpler, more reproducible workflow
- Uses study metrics (ME, MPE instead of MAPE)

## 🔗 Integration with Streamlit Dashboard

To add study protocol results to your dashboard:

```python
# In scripts/dashboard_app.py

from arima_garch_study_protocol import ARIMAGARCHStudyProtocol
from study_diagnostics_report import generate_study_report

# After running your pipeline
protocol = ARIMAGARCHStudyProtocol()
# ... run 9 steps ...

# Display in Streamlit
st.write("### Study Protocol Results")
col1, col2, col3, col4 = st.columns(4)
col1.metric("ME", f"{results['me']:.6f}")
col2.metric("RMSE", f"{results['rmse']:.6f}")
col3.metric("MAE", f"{results['mae']:.6f}")
col4.metric("MPE", f"{results['mpe']:.4f}%")

# Show diagnostic plots
st.image("arima_residual_diagnostics.png")
```

## 💡 Tips

1. **Start with Study Protocol** to understand the methodology
2. **Compare with your Optimizer** to see practical differences
3. **Use Study Metrics** for publication/reporting
4. **Keep Optimizer for Production** (more robust)
5. **Generate both reports** for comprehensive analysis

---

For more details, see `ARIMA_GARCH_STUDY_INTEGRATION.md` and `STUDY_PROTOCOL_QUICK_REF.md`.
