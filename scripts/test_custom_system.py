#!/usr/bin/env python3
"""
Test Custom Trading System

Downloads CRWD data at all required timeframes and validates
your custom trading strategy.

Usage:
    python test_custom_system.py
"""

import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import logging

from custom_trading_ensemble import CustomTradingEnsemble

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def download_multi_timeframe_data(symbol: str = 'CRWD',
                                  period: str = '2y') -> dict:
    """
    Download data at all required timeframes for your strategy.

    Args:
        symbol: Stock symbol
        period: Data period

    Returns:
        Dictionary with DataFrames for each timeframe
    """
    logger.info(f"Downloading {symbol} data for {period}...")

    data = {}

    # Download each timeframe
    timeframes = {
        '10min': '1h',  # Use 1hr as base, will resample to 15min
        '1hr': '1h',
        '4hr': '4h',  # Not directly available, will resample
        'daily': '1d',
        'weekly': '1wk'
    }

    for name, interval in timeframes.items():
        try:
            if interval == '4h':
                # Download 1hr and resample to 4hr
                logger.info(f"  Downloading 1hr data to resample to 4hr...")
                df_1hr = yf.download(symbol, period=period, interval='1h', progress=False)

                # Handle MultiIndex columns
                if isinstance(df_1hr.columns, pd.MultiIndex):
                    df_1hr.columns = df_1hr.columns.get_level_values(0).str.lower()

                # Resample to 4hr
                df_4hr = pd.DataFrame()
                df_4hr['open'] = df_1hr['open'].resample('4h').first()
                df_4hr['high'] = df_1hr['high'].resample('4h').max()
                df_4hr['low'] = df_1hr['low'].resample('4h').min()
                df_4hr['close'] = df_1hr['close'].resample('4h').last()
                df_4hr['volume'] = df_1hr['volume'].resample('4h').sum()
                df_4hr = df_4hr.dropna()

                data[name] = df_4hr
                logger.info(f"  ✅ {name}: {len(df_4hr)} samples")
            elif name == '10min':
                # Download 1hr and resample to 15min for 10min timeframe
                logger.info(f"  Downloading 1hr data to resample to 15min...")
                df_1hr = yf.download(symbol, period=period, interval='1h', progress=False)

                # Handle MultiIndex columns
                if isinstance(df_1hr.columns, pd.MultiIndex):
                    df_1hr.columns = df_1hr.columns.get_level_values(0).str.lower()

                # Resample to 15min
                df_10min = pd.DataFrame()
                df_10min['open'] = df_1hr['open'].resample('15min').first()
                df_10min['high'] = df_1hr['high'].resample('15min').max()
                df_10min['low'] = df_1hr['low'].resample('15min').min()
                df_10min['close'] = df_1hr['close'].resample('15min').last()
                df_10min['volume'] = df_1hr['volume'].resample('15min').sum()
                df_10min = df_10min.dropna()

                data[name] = df_10min
                logger.info(f"  ✅ {name}: {len(df_10min)} samples")
            else:
                logger.info(f"  Downloading {name} ({interval})...")
                df = yf.download(symbol, period=period, interval=interval, progress=False)

                # Standardize column names - handle MultiIndex columns
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0).str.lower()
                else:
                    df.columns = df.columns.str.lower()
                data[name] = df
                logger.info(f"  ✅ {name}: {len(df)} samples")

        except Exception as e:
            logger.error(f"  ❌ Failed to download {name}: {e}")
            return None

    logger.info(f"\n✅ Downloaded all timeframes for {symbol}")
    return data


def validate_custom_system(symbol: str = 'CRWD'):
    """
    Validate your custom trading system.

    Tests:
    1. Feature generation
    2. Model training
    3. Prediction
    4. Accuracy metrics
    """
    print("="*80)
    print("CUSTOM TRADING SYSTEM VALIDATION")
    print("="*80)
    print(f"\nSymbol: {symbol}")
    print(f"Strategy: Your Multi-Timeframe Wave Analogy System")
    print(f"Timeframes: Weekly, Daily, 4hr (decision), 1hr, 10min")
    print()

    # Download data
    data = download_multi_timeframe_data(symbol)
    if data is None:
        print("❌ Failed to download data")
        return

    # Split data: 80% train, 20% test
    print("\nSplitting data (80% train, 20% test)...")

    split_data = {}
    for timeframe, df in data.items():
        split_idx = int(len(df) * 0.8)
        split_data[f'{timeframe}_train'] = df.iloc[:split_idx]
        split_data[f'{timeframe}_test'] = df.iloc[split_idx:]
        print(f"  {timeframe}: {split_idx} train, {len(df)-split_idx} test")

    # Initialize ensemble
    print("\n" + "="*80)
    print("TRAINING YOUR CUSTOM ENSEMBLE")
    print("="*80)

    ensemble = CustomTradingEnsemble()

    # Train
    try:
        ensemble.train(
            df_10min=split_data['10min_train'],
            df_1hr=split_data['1hr_train'],
            df_4hr=split_data['4hr_train'],
            df_daily=split_data['daily_train'],
            df_weekly=split_data['weekly_train']
        )
    except Exception as e:
        print(f"\n❌ Training failed: {e}")
        import traceback
        traceback.print_exc()
        return

    # Evaluate on test set
    print("\n" + "="*80)
    print("EVALUATING ON TEST SET")
    print("="*80)

    try:
        results = ensemble.evaluate(
            df_10min=split_data['10min_test'],
            df_1hr=split_data['1hr_test'],
            df_4hr=split_data['4hr_test'],
            df_daily=split_data['daily_test'],
            df_weekly=split_data['weekly_test']
        )

        print(f"\n✅ Test Results:")
        print(f"  Overall Accuracy: {results['accuracy']*100:.2f}%")
        print(f"  High Confidence Accuracy: {results['high_confidence_accuracy']*100:.2f}%")
        print(f"  High Confidence Samples: {results['high_confidence_samples']}/{results['total_samples']}")

        # Success criteria
        print("\n" + "="*80)
        print("SUCCESS CRITERIA CHECK")
        print("="*80)

        target_accuracy = 0.54
        if results['accuracy'] >= target_accuracy:
            print(f"\n✅ PASSED: {results['accuracy']*100:.2f}% >= {target_accuracy*100}%")
            print("   System ready for walk-forward validation!")
        else:
            gap = (target_accuracy - results['accuracy']) * 100
            print(f"\n⚠️  CLOSE: {results['accuracy']*100:.2f}% (need {gap:.2f}% more)")
            print("   Suggestions:")
            print("   1. Try walk-forward validation (may perform better)")
            print("   2. Test on different stock (TSM, SOFI)")
            print("   3. Tune XGBoost hyperparameters")

    except Exception as e:
        print(f"\n❌ Evaluation failed: {e}")
        import traceback
        traceback.print_exc()
        return

    # Generate sample predictions
    print("\n" + "="*80)
    print("SAMPLE PREDICTIONS (Last 5)")
    print("="*80)

    try:
        predictions = ensemble.predict(
            df_10min=split_data['10min_test'],
            df_1hr=split_data['1hr_test'],
            df_4hr=split_data['4hr_test'],
            df_daily=split_data['daily_test'],
            df_weekly=split_data['weekly_test']
        )

        print(predictions.tail().to_string())

    except Exception as e:
        print(f"❌ Prediction failed: {e}")

    print("\n" + "="*80)
    print("VALIDATION COMPLETE")
    print("="*80)
    print("\nNext Steps:")
    print("1. Review feature importance above")
    print("2. If accuracy >= 54%, run walk-forward validation:")
    print("   python run_walk_forward_validation_custom.py")
    print("3. If accuracy < 54%, try:")
    print("   - Test TSM instead: python test_custom_system.py --symbol TSM")
    print("   - Tune parameters")
    print("="*80)


if __name__ == "__main__":
    import sys

    # Parse arguments
    symbol = 'CRWD'
    if len(sys.argv) > 1:
        if '--symbol' in sys.argv:
            idx = sys.argv.index('--symbol')
            symbol = sys.argv[idx + 1]

    validate_custom_system(symbol)
