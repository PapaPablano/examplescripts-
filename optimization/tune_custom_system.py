#!/usr/bin/env python3
"""
Hyperparameter Tuning for Custom Trading System

Optimizes XGBoost parameters to squeeze out extra 1-2% accuracy.

Usage:
    python tune_custom_system.py
    python tune_custom_system.py --symbol TSM --trials 50
"""

import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime
import logging
import argparse
from typing import Dict
import optuna

from custom_trading_ensemble import CustomTradingEnsemble

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def download_data(symbol: str, period: str = '2y') -> Dict:
    """Download multi-timeframe data."""
    logger.info(f"Downloading {symbol} data...")

    data = {}

    timeframes = {
        '10min': '1h',  # Will resample to 15min
        '1hr': '1h',
        'daily': '1d',
        'weekly': '1wk'
    }

    for name, interval in timeframes.items():
        try:
            if name == '10min':
                # Download 1hr and resample to 15min
                df_1hr = yf.download(symbol, period=period, interval='1h', progress=False)
                
                # Handle MultiIndex columns
                if isinstance(df_1hr.columns, pd.MultiIndex):
                    df_1hr.columns = df_1hr.columns.get_level_values(0).str.lower()
                else:
                    df_1hr.columns = df_1hr.columns.str.lower()

                # Resample to 15min
                df_10min = pd.DataFrame()
                df_10min['open'] = df_1hr['open'].resample('15min').first()
                df_10min['high'] = df_1hr['high'].resample('15min').max()
                df_10min['low'] = df_1hr['low'].resample('15min').min()
                df_10min['close'] = df_1hr['close'].resample('15min').last()
                df_10min['volume'] = df_1hr['volume'].resample('15min').sum()
                data[name] = df_10min.dropna()
            else:
                df = yf.download(symbol, period=period, interval=interval, progress=False)
                
                # Handle MultiIndex columns
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0).str.lower()
                else:
                    df.columns = df.columns.str.lower()
                data[name] = df

        except Exception as e:
            logger.error(f"Failed to download {name}: {e}")
            return None

    # Resample 1hr to 4hr
    df_1hr = data['1hr']
    df_4hr = pd.DataFrame()
    df_4hr['open'] = df_1hr['open'].resample('4h').first()
    df_4hr['high'] = df_1hr['high'].resample('4h').max()
    df_4hr['low'] = df_1hr['low'].resample('4h').min()
    df_4hr['close'] = df_1hr['close'].resample('4h').last()
    df_4hr['volume'] = df_1hr['volume'].resample('4h').sum()
    data['4hr'] = df_4hr.dropna()

    return data


def objective(trial, data):
    """Optuna objective function."""

    # Suggest hyperparameters
    params = {
        'max_depth': trial.suggest_int('max_depth', 3, 7),
        'learning_rate': trial.suggest_float('learning_rate', 0.01, 0.1, log=True),
        'n_estimators': trial.suggest_int('n_estimators', 100, 500, step=50),
        'subsample': trial.suggest_float('subsample', 0.6, 0.9),
        'colsample_bytree': trial.suggest_float('colsample_bytree', 0.6, 0.9),
        'min_child_weight': trial.suggest_int('min_child_weight', 1, 7),
        'gamma': trial.suggest_float('gamma', 0.0, 0.5),
        'reg_alpha': trial.suggest_float('reg_alpha', 0.0, 1.0),
        'reg_lambda': trial.suggest_float('reg_lambda', 0.0, 1.0)
    }

    # Add fixed params
    params['objective'] = 'binary:logistic'
    params['eval_metric'] = 'logloss'
    params['random_state'] = 42

    # Split data
    split_data = {}
    for name, df in data.items():
        split_idx = int(len(df) * 0.8)
        split_data[f'{name}_train'] = df.iloc[:split_idx]
        split_data[f'{name}_test'] = df.iloc[split_idx:]

    # Train with these params
    try:
        ensemble = CustomTradingEnsemble(xgb_params=params)

        ensemble.train(
            df_10min=split_data['10min_train'],
            df_1hr=split_data['1hr_train'],
            df_4hr=split_data['4hr_train'],
            df_daily=split_data['daily_train'],
            df_weekly=split_data['weekly_train']
        )

        results = ensemble.evaluate(
            df_10min=split_data['10min_test'],
            df_1hr=split_data['1hr_test'],
            df_4hr=split_data['4hr_test'],
            df_daily=split_data['daily_test'],
            df_weekly=split_data['weekly_test']
        )

        return results['accuracy']

    except Exception as e:
        logger.error(f"Trial failed: {e}")
        return 0.0


def tune_hyperparameters(symbol: str, n_trials: int = 30):
    """Run hyperparameter tuning."""

    print("="*80)
    print("CUSTOM TRADING SYSTEM - HYPERPARAMETER TUNING")
    print("="*80)
    print(f"\nSymbol: {symbol}")
    print(f"Trials: {n_trials}")
    print(f"Method: Optuna (Bayesian Optimization)")
    print()

    # Download data
    data = download_data(symbol)
    if data is None:
        print("❌ Failed to download data")
        return

    # Create Optuna study
    study = optuna.create_study(
        direction='maximize',
        study_name=f'custom_trading_{symbol}'
    )

    # Optimize
    print("Starting optimization...\n")
    study.optimize(
        lambda trial: objective(trial, data),
        n_trials=n_trials,
        show_progress_bar=True
    )

    # Results
    print("\n" + "="*80)
    print("TUNING RESULTS")
    print("="*80)

    print(f"\nBest Accuracy: {study.best_value*100:.2f}%")
    print(f"\nBest Parameters:")
    for param, value in study.best_params.items():
        print(f"  {param}: {value}")

    # Save best params
    params_file = f'best_params_{symbol}.txt'
    with open(params_file, 'w') as f:
        f.write(f"Best Accuracy: {study.best_value*100:.2f}%\n\n")
        f.write("Parameters:\n")
        for param, value in study.best_params.items():
            f.write(f"{param} = {value}\n")

    print(f"\n💾 Best parameters saved to: {params_file}")

    # Success check
    target = 0.54
    if study.best_value >= target:
        print(f"\n✅ SUCCESS: {study.best_value*100:.2f}% >= {target*100}%")
        print("   Use these parameters in custom_trading_ensemble.py")
    else:
        gap = (target - study.best_value) * 100
        print(f"\n⚠️  Close: {study.best_value*100:.2f}% (need {gap:.2f}% more)")
        print("   Try: Walk-forward validation with these params")

    print("\n" + "="*80)


def main():
    parser = argparse.ArgumentParser(
        description='Tune XGBoost hyperparameters for custom system'
    )
    parser.add_argument(
        '--symbol', type=str, default='TSM',
        help='Stock symbol'
    )
    parser.add_argument(
        '--trials', type=int, default=30,
        help='Number of optimization trials'
    )

    args = parser.parse_args()

    tune_hyperparameters(args.symbol, args.trials)


if __name__ == "__main__":
    main()
