"""
Test ARIMA-GARCH study protocol on CLSK (high-volatility stock).
This stock is expected to show ARCH effects (volatility clustering).
"""

from __future__ import annotations

import warnings
from pathlib import Path

import pandas as pd
import numpy as np

warnings.filterwarnings('ignore')

from arima_garch_study_protocol import ARIMAGARCHStudyProtocol


def load_clsk_data(csv_path: Path, test_size: int = 15) -> tuple:
    """Load CLSK data and extract close prices."""
    try:
        # Try reading with standard columns
        df = pd.read_csv(csv_path)
        
        # Display columns for debugging
        print(f"Available columns: {df.columns.tolist()[:10]}...")
        
        # Extract close price - try different column names
        if 'close' in df.columns:
            close_col = 'close'
        elif 'Close' in df.columns:
            close_col = 'Close'
        else:
            # Find numeric column with most data
            numeric_cols = df.select_dtypes(include=[np.number]).columns
            print(f"Numeric columns: {numeric_cols.tolist()}")
            close_col = numeric_cols[4] if len(numeric_cols) > 4 else numeric_cols[-1]
        
        prices = pd.to_numeric(df[close_col], errors='coerce').dropna()
        prices = prices.astype(float)
        
        print(f"Loaded {len(prices)} price observations")
        print(f"Price range: {prices.min():.2f} - {prices.max():.2f}")
        
        # Split
        train_size = len(prices) - test_size
        train = prices.iloc[:train_size]
        test = prices.iloc[train_size:]
        full_series = prices
        
        return full_series, train, test
        
    except Exception as e:
        print(f"Error loading data: {e}")
        raise


def run_clsk_study():
    """Run ARIMA-GARCH study on CLSK high-volatility stock."""
    
    csv_path = Path("NASDAQ_CLSK, 1D_1b5fb.csv")
    
    if not csv_path.exists():
        print(f"Error: {csv_path} not found")
        return
    
    print("="*70)
    print("ARIMA-GARCH STUDY ON HIGH-VOLATILITY STOCK: CLSK (Compute Stocks)")
    print("="*70)
    print("Expected: ARCH effects present due to volatility clustering")
    print()
    
    # Load data
    full_series, train, test = load_clsk_data(csv_path, test_size=15)
    
    print(f"\nTotal observations: {len(full_series)}")
    print(f"Training set: {len(train)} observations")
    print(f"Test set: {len(test)} observations")
    print(f"Training price range: ${train.min():.2f} - ${train.max():.2f}")
    print(f"Test price range: ${test.min():.2f} - ${test.max():.2f}")
    
    # Calculate returns volatility to show high volatility
    returns = full_series.pct_change().dropna()
    print(f"\nReturn volatility (std): {returns.std()*100:.2f}%")
    print(f"Return range: {returns.min()*100:.2f}% to {returns.max()*100:.2f}%")
    
    # Run protocol
    protocol = ARIMAGARCHStudyProtocol(significance_level=0.05)
    
    # Step 1: Stationarity test
    adf_result = protocol.step1_adf_test(train)
    
    # Step 2: Differencing if needed
    if not adf_result['is_stationary']:
        stationary = protocol.step2_differencing(max_diff=2)
    
    # Step 3: ARIMA order selection
    arima_order = protocol.step3_arima_order_selection(
        p_range=range(0, 4),
        q_range=range(0, 4)
    )
    
    # Step 4: Fit ARIMA and test residuals
    residual_tests = protocol.step4_fit_arima_and_test_residuals(arima_order)
    
    # Step 5: ARCH test - THIS IS THE KEY DIFFERENCE
    arch_result = protocol.step5_arch_test(residual_tests['residuals'])
    
    print("\n" + "="*70)
    print("CRITICAL DECISION POINT")
    print("="*70)
    
    if arch_result['arch_effects']:
        print("✓✓✓ ARCH EFFECTS DETECTED ✓✓✓")
        print("This stock exhibits volatility clustering!")
        print("Proceeding with GARCH modeling...\n")
        
        # Step 6: GARCH order selection
        garch_order = protocol.step6_garch_order_selection(
            p_range=range(1, 3),
            q_range=range(1, 3)
        )
        
        # Step 7: Fit ARIMA-GARCH
        protocol.step7_fit_arima_garch(arima_order, garch_order)
        
        # Step 8: Final diagnostics
        final_diag = protocol.step8_final_residual_diagnostics()
        
        # Step 9: Forecast and evaluate
        forecast_results = protocol.step9_forecast_and_evaluate(
            test_data=test,
            horizon=len(test)
        )
        
        # Save results
        output_path = Path("clsk_arima_garch_study_results.csv")
        forecast_results['forecast_df'].to_csv(output_path, index=False)
        print(f"\n✓ Results saved to {output_path}")
        
        return {
            'has_arch': True,
            'arima_order': arima_order,
            'garch_order': garch_order,
            'metrics': {
                'ME': forecast_results['me'],
                'RMSE': forecast_results['rmse'],
                'MAE': forecast_results['mae'],
                'MPE': forecast_results['mpe']
            }
        }
    
    else:
        print("✗✗✗ NO ARCH EFFECTS DETECTED ✗✗✗")
        print("This stock does NOT exhibit significant volatility clustering")
        print("ARIMA-only model sufficient. GARCH not warranted.\n")
        
        return {
            'has_arch': False,
            'arima_order': arima_order,
            'garch_order': None,
            'metrics': None
        }


if __name__ == "__main__":
    result = run_clsk_study()
    
    print("\n" + "="*70)
    print("SUMMARY")
    print("="*70)
    print(f"ARCH Effects: {'YES ✓' if result['has_arch'] else 'NO ✗'}")
    print(f"ARIMA Order: {result['arima_order']}")
    print(f"GARCH Order: {result['garch_order']}")
    
    if result['metrics']:
        print("\nForecast Metrics:")
        print(f"  ME:   {result['metrics']['ME']:.6f}")
        print(f"  RMSE: {result['metrics']['RMSE']:.6f}")
        print(f"  MAE:  {result['metrics']['MAE']:.6f}")
        print(f"  MPE:  {result['metrics']['MPE']:.4f}%")
    print("="*70)
