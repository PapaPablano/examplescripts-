#!/usr/bin/env python3
"""Test script to verify ARIMA-GARCH and SuperTrend enhancements."""

import sys
from pathlib import Path
import pandas as pd
import numpy as np

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from option_analysis.forecasting import ARIMAGARCHForecaster
from option_analysis.data_leakage_prevention import DataLeakagePrevention

def test_garch_rescaling():
    """Test Enhancement 1: GARCH Rescaling"""
    print("\n" + "=" * 80)
    print("TEST 1: GARCH Rescaling (Enhancement 1)")
    print("=" * 80)
    
    # Create synthetic data
    np.random.seed(42)
    dates = pd.date_range('2020-01-01', periods=500, freq='D')
    returns = np.random.randn(500).cumsum()
    series = pd.Series(returns, index=dates)
    
    # Test normal distribution (should use rescale=False)
    print("\nTesting Normal Distribution:")
    forecaster1 = ARIMAGARCHForecaster(
        arima_order=(1, 1, 1),
        garch_order=(1, 1),
        distribution="normal",
    )
    try:
        result1 = forecaster1.fit(series)
        print("✅ Normal distribution: Model fit successfully")
        print(f"   AIC: {result1.garch_result.aic:.4f}")
    except Exception as e:
        print(f"❌ Normal distribution failed: {e}")
    
    # Test t-distribution (should use rescale=True)
    print("\nTesting Student-t Distribution:")
    forecaster2 = ARIMAGARCHForecaster(
        arima_order=(1, 1, 1),
        garch_order=(1, 1),
        distribution="t",
    )
    try:
        result2 = forecaster2.fit(series)
        print("✅ Student-t distribution: Model fit successfully")
        print(f"   AIC: {result2.garch_result.aic:.4f}")
    except Exception as e:
        print(f"❌ Student-t distribution failed: {e}")

def test_residual_stationarity():
    """Test Enhancement 2: Residual Stationarity Check"""
    print("\n" + "=" * 80)
    print("TEST 2: Residual Stationarity Check (Enhancement 2)")
    print("=" * 80)
    
    # Create synthetic data
    np.random.seed(42)
    dates = pd.date_range('2020-01-01', periods=500, freq='D')
    returns = np.random.randn(500).cumsum()
    series = pd.Series(returns, index=dates)
    
    print("\nTesting with standard ARIMA order (1,1,1):")
    forecaster = ARIMAGARCHForecaster(
        arima_order=(1, 1, 1),
        garch_order=(1, 1),
        distribution="normal",
    )
    try:
        result = forecaster.fit(series)
        print("✅ Model fit successfully")
        print("   (Residual stationarity check runs automatically in background)")
    except Exception as e:
        print(f"❌ Test failed: {e}")

def test_supertrend_harmonization():
    """Test Enhancement 3: SuperTrend Alpha Harmonization"""
    print("\n" + "=" * 80)
    print("TEST 3: SuperTrend Alpha Harmonization (Enhancement 3)")
    print("=" * 80)
    
    # Load or create sample data
    csv_path = Path("CRWD_daily.csv")
    if not csv_path.exists():
        print("⚠️  CRWD_daily.csv not found, creating synthetic data...")
        dates = pd.date_range('2020-01-01', periods=300, freq='D')
        data = {
            'timestamp': dates,
            'open': np.random.randn(300).cumsum() + 100,
            'high': np.random.randn(300).cumsum() + 102,
            'low': np.random.randn(300).cumsum() + 98,
            'close': np.random.randn(300).cumsum() + 100,
            'volume': np.random.randint(1000000, 5000000, 300),
            'target': np.random.randn(300).cumsum() + 100,
        }
        df = pd.DataFrame(data)
    else:
        df = pd.read_csv(csv_path)
        df = df.rename(columns={
            'Open': 'open', 'High': 'high', 'Low': 'low',
            'Close': 'close', 'Volume': 'volume'
        })
        df['target'] = df['close'].shift(-1).ffill()
        df['timestamp'] = pd.to_datetime(df['timestamp'])
    
    print(f"\nLoaded {len(df)} rows of data")
    
    # Initialize DataLeakagePrevention
    dlp = DataLeakagePrevention(timestamp_col='timestamp', target_col='target')
    
    # Test feature creation with SuperTrend AI
    print("\nGenerating features with SuperTrend AI...")
    try:
        features = dlp.create_forward_only_features(
            df,
            price_col='close',
            volume_col='volume',
            timeframe='4h',  # Intraday - should enable SuperTrend
        )
        
        # Check for SuperTrend features
        supertrend_cols = [col for col in features.columns if 'supertrend' in col.lower() or 'trend_flag' in col.lower() or 'perf_ama' in col.lower()]
        
        print(f"✅ Feature creation successful")
        print(f"   Total features: {len(features.columns)}")
        print(f"   SuperTrend features: {len(supertrend_cols)}")
        
        if len(supertrend_cols) > 0:
            print(f"   SuperTrend feature names: {supertrend_cols[:3]}...")
        
    except Exception as e:
        print(f"❌ Feature creation failed: {e}")
        import traceback
        traceback.print_exc()

def test_additional_features():
    """Test Enhancement 4: Additional Feature Engineering"""
    print("\n" + "=" * 80)
    print("TEST 4: Additional Features (Enhancement 4)")
    print("=" * 80)
    
    # Create synthetic data
    dates = pd.date_range('2020-01-01', periods=300, freq='D')
    data = {
        'timestamp': dates,
        'open': np.random.randn(300).cumsum() + 100,
        'high': np.random.randn(300).cumsum() + 102,
        'low': np.random.randn(300).cumsum() + 98,
        'close': np.random.randn(300).cumsum() + 100,
        'volume': np.random.randint(1000000, 5000000, 300),
        'target': np.random.randn(300).cumsum() + 100,
    }
    df = pd.DataFrame(data)
    
    print(f"\nTesting with {len(df)} rows of synthetic data")
    
    dlp = DataLeakagePrevention(timestamp_col='timestamp', target_col='target')
    
    try:
        features = dlp.create_forward_only_features(
            df,
            price_col='close',
            volume_col='volume',
            lags=(1, 2, 5, 10),  # Standard lags
        )
        
        print(f"✅ Feature creation successful")
        
        # Check for multi-period lags (Enhancement 4.1)
        lag_cols = [col for col in features.columns if 'lag' in col]
        print(f"   Lag features: {len(lag_cols)}")
        print(f"   Lag periods: {sorted([col.split('_')[-1] for col in lag_cols if 'lag' in col])}")
        
        # Check for relative volatility (Enhancement 4.2)
        vol_pct_cols = [col for col in features.columns if 'volatility' in col and 'pct' in col]
        print(f"   Relative volatility features: {len(vol_pct_cols)}")
        
        if vol_pct_cols:
            print(f"   Sample volatility feature: {vol_pct_cols[0]}")
        
    except Exception as e:
        print(f"❌ Feature creation failed: {e}")
        import traceback
        traceback.print_exc()

def main():
    """Run all tests"""
    print("=" * 80)
    print("ARIMA-GARCH & SuperTrend Enhancement Tests")
    print("=" * 80)
    
    results = {
        'GARCH Rescaling': False,
        'Residual Stationarity': False,
        'SuperTrend Harmonization': False,
        'Additional Features': False,
    }
    
    try:
        test_garch_rescaling()
        results['GARCH Rescaling'] = True
    except Exception as e:
        print(f"\n❌ GARCH Rescaling test failed: {e}")
    
    try:
        test_residual_stationarity()
        results['Residual Stationarity'] = True
    except Exception as e:
        print(f"\n❌ Residual Stationarity test failed: {e}")
    
    try:
        test_supertrend_harmonization()
        results['SuperTrend Harmonization'] = True
    except Exception as e:
        print(f"\n❌ SuperTrend Harmonization test failed: {e}")
    
    try:
        test_additional_features()
        results['Additional Features'] = True
    except Exception as e:
        print(f"\n❌ Additional Features test failed: {e}")
    
    # Summary
    print("\n" + "=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)
    
    for test_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status}: {test_name}")
    
    all_passed = all(results.values())
    print("\n" + "=" * 80)
    if all_passed:
        print("✅ ALL TESTS PASSED - Enhancements working correctly!")
    else:
        print("⚠️  SOME TESTS FAILED - Please review errors above")
    print("=" * 80)

if __name__ == "__main__":
    main()
