#!/usr/bin/env python
"""
Example: ARIMA-GARCH Study with Alpha Vantage Client Integration

This example demonstrates how to use the foolproof Alpha Vantage client
with the ARIMA-GARCH study protocol, supporting any interval.
"""

import os
import sys
import datetime as dt
from pathlib import Path

import pandas as pd

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from option_analysis.data_providers import AlphaVantageClient, AlphaConfig
from arima_garch_study_protocol import ARIMAGARCHStudyProtocol


def get_api_key() -> str:
    """Get API key from secrets or environment."""
    try:
        import streamlit as st
        key = st.secrets.get("ALPHAVANTAGE_API_KEY", "")
        if key:
            return key
    except Exception:
        pass
    
    return os.getenv("ALPHAVANTAGE_API_KEY", "")


def fetch_stock_data(
    symbol: str,
    interval: str = "1d",
    days: int = 365,
    api_key: str = None
) -> pd.DataFrame:
    """
    Fetch stock data using foolproof Alpha Vantage client.
    
    Args:
        symbol: Stock ticker
        interval: Time interval (1min, 5min, 15min, 30min, 60min, 1d, 1w, 1mo)
        days: Historical days to fetch
        api_key: Alpha Vantage API key
    
    Returns:
        DataFrame with columns: timestamp, open, high, low, close, volume
    """
    if not api_key:
        api_key = get_api_key()
    
    if not api_key:
        raise ValueError("ALPHAVANTAGE_API_KEY not configured")
    
    # Create client
    cfg = AlphaConfig(
        api_key=api_key,
        adjusted=True,
        extended_hours=True,
        per_minute_limit=5  # Free tier
    )
    client = AlphaVantageClient(cfg)
    
    # Calculate time window
    end = dt.datetime.utcnow()
    start = end - dt.timedelta(days=days)
    
    print(f"\n{'='*60}")
    print(f"Fetching {symbol} ({interval})")
    print(f"{'='*60}")
    print(f"Window: {start.date()} to {end.date()}")
    print(f"Requesting from Alpha Vantage...")
    
    # Fetch data
    df = client.fetch(
        symbol=symbol,
        start=start,
        end=end,
        interval=interval,
        use_month_paging=True  # For intraday, pages by month
    )
    
    print(f"✓ Received {len(df)} bars")
    print(f"  Timestamp range: {df['timestamp'].min()} to {df['timestamp'].max()}")
    print(f"  Close range: {df['close'].min():.2f} to {df['close'].max():.2f}")
    
    return df


def prepare_for_garch(df: pd.DataFrame, target_interval: str = "1d") -> pd.Series:
    """
    Prepare data for ARIMA-GARCH by resampling to daily if needed.
    
    Args:
        df: DataFrame with timestamp and close columns
        target_interval: Target interval for study (default: 1d)
    
    Returns:
        Series with daily close prices
    """
    if target_interval == "1d":
        # Already daily
        return df.set_index("timestamp")["close"].sort_index()
    
    # Resample to daily
    print(f"\nResampling from {target_interval} to 1d...")
    daily = df.set_index("timestamp")["close"].resample("1D").last().dropna()
    print(f"✓ Resampled to {len(daily)} daily bars")
    return daily


def run_arima_garch_with_alphavantage(
    symbol: str,
    interval: str = "1d",
    days: int = 365,
    test_days: int = 15
):
    """
    Complete example: Fetch data from Alpha Vantage and run ARIMA-GARCH study.
    
    Args:
        symbol: Stock ticker
        interval: Time interval for fetching
        days: Historical days to fetch
        test_days: Out-of-sample test window
    """
    
    # Step 1: Fetch data from Alpha Vantage
    df = fetch_stock_data(symbol, interval=interval, days=days)
    
    # Step 2: Prepare for GARCH (ensure daily)
    prices = prepare_for_garch(df, target_interval="1d")
    
    # Step 3: Split into train/test
    train_size = len(prices) - test_days
    train = prices.iloc[:train_size]
    test = prices.iloc[train_size:]
    
    print(f"\n{'='*60}")
    print(f"ARIMA-GARCH Study Protocol")
    print(f"{'='*60}")
    print(f"Train set: {len(train)} observations")
    print(f"Test set: {len(test)} observations")
    
    # Step 4: Run protocol
    protocol = ARIMAGARCHStudyProtocol(significance_level=0.05)
    
    # Step 1: ADF test
    adf_result = protocol.step1_adf_test(train)
    
    # Step 2: Differencing
    if not adf_result['is_stationary']:
        stationary = protocol.step2_differencing(max_diff=2)
    
    # Step 3: ARIMA order selection
    arima_order = protocol.step3_arima_order_selection(
        p_range=range(0, 4),
        q_range=range(0, 4)
    )
    
    # Step 4: Fit ARIMA and test residuals
    residual_tests = protocol.step4_fit_arima_and_test_residuals(arima_order)
    
    # Step 5: ARCH test
    arch_result = protocol.step5_arch_test(residual_tests['residuals'])
    
    if arch_result['arch_effects']:
        print("\n✓ ARCH effects detected; proceeding with GARCH model")
        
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
        output_path = Path(f"arima_garch_{symbol}_{interval}_results.csv")
        forecast_results['forecast_df'].to_csv(output_path, index=False)
        print(f"\n✓ Results saved to {output_path}")
        
        # Summary
        print(f"\n{'='*60}")
        print(f"Summary")
        print(f"{'='*60}")
        print(f"Symbol: {symbol}")
        print(f"Interval: {interval}")
        print(f"ARIMA: {arima_order}")
        print(f"GARCH: {garch_order}")
        print(f"\nForecast Accuracy:")
        print(f"  ME:   {forecast_results['me']:.6f}")
        print(f"  RMSE: {forecast_results['rmse']:.6f}")
        print(f"  MAE:  {forecast_results['mae']:.6f}")
        print(f"  MPE:  {forecast_results['mpe']:.4f}%")
        
        return forecast_results
    
    else:
        print("\n✗ No ARCH effects detected; GARCH not warranted")
        print("Proceeding with ARIMA-only forecast...")
        
        # Still run forecasts with ARIMA
        forecast_results = protocol.step9_forecast_and_evaluate(
            test_data=test,
            horizon=len(test)
        )
        
        return forecast_results


def main():
    """Example run."""
    print("\n" + "="*60)
    print("ARIMA-GARCH Study with Alpha Vantage Client")
    print("="*60)
    
    # Check API key
    api_key = get_api_key()
    if not api_key:
        print("\n❌ Error: ALPHAVANTAGE_API_KEY not configured")
        print("   Set via: export ALPHAVANTAGE_API_KEY=<your-key>")
        print("   Or add to: ~/.streamlit/secrets.toml")
        return 1
    
    print(f"\n✓ API Key configured: {api_key[:5]}...{api_key[-4:]}")
    
    # Run example
    try:
        results = run_arima_garch_with_alphavantage(
            symbol="CRWD",
            interval="1d",      # Daily bars
            days=365,           # 1 year of history
            test_days=15        # 15 days out-of-sample
        )
        print("\n✅ Study completed successfully!")
        return 0
    
    except Exception as e:
        print(f"\n❌ Error: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
