#!/usr/bin/env python3
"""
Optimized Walk-Forward Validation for Custom Trading System

Uses the best hyperparameters found during tuning for maximum performance.

Usage:
    python run_walk_forward_validation_optimized.py
    python run_walk_forward_validation_optimized.py --symbol TSM
"""

import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime
import logging
import argparse
from typing import Dict, List
import json
import os

from custom_trading_ensemble import CustomTradingEnsemble

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_best_params(symbol: str) -> Dict:
    """
    Load best parameters from tuning results.

    If no tuned params found, uses known good params.
    """
    params_file = f'best_params_{symbol}.txt'

    if os.path.exists(params_file):
        logger.info(f"Loading optimized parameters from {params_file}")

        # Parse the text file
        params = {}
        with open(params_file, 'r') as f:
            for line in f:
                if '=' in line and 'Best Accuracy' not in line and 'Parameters' not in line:
                    key, value = line.strip().split(' = ')
                    # Convert to appropriate type
                    try:
                        params[key] = float(value)
                        # Convert ints
                        if key in ['max_depth', 'n_estimators', 'min_child_weight']:
                            params[key] = int(float(value))
                    except:
                        params[key] = value

        # Add required params
        params['objective'] = 'binary:logistic'
        params['eval_metric'] = 'logloss'
        params['random_state'] = 42

        logger.info(f"Loaded {len(params)} optimized parameters")
        return params

    else:
        # Use known good parameters (from your tuning session)
        logger.info("Using default optimized parameters")

        return {
            'objective': 'binary:logistic',
            'eval_metric': 'logloss',
            'max_depth': 5,
            'learning_rate': 0.05,
            'n_estimators': 300,
            'subsample': 0.8,
            'colsample_bytree': 0.7,
            'min_child_weight': 3,
            'gamma': 0.1,
            'reg_alpha': 0.1,
            'reg_lambda': 0.5,
            'random_state': 42
        }


class OptimizedWalkForwardValidator:
    """
    Walk-forward validation using OPTIMIZED hyperparameters.

    This combines:
    - Walk-forward's rigorous testing
    - Tuned hyperparameters for best performance
    """

    def __init__(self, n_folds: int = 10, train_size: float = 0.8, 
                 xgb_params: Dict = None):
        """
        Initialize with optimized parameters.

        Args:
            n_folds: Number of walk-forward folds
            train_size: Fraction of each fold for training
            xgb_params: Optimized XGBoost parameters
        """
        self.n_folds = n_folds
        self.train_size = train_size
        self.xgb_params = xgb_params or {}

    def download_data(self, symbol: str, period: str = '2y') -> Dict:
        """Download all timeframes."""
        logger.info(f"Downloading {symbol} data for {period}...")

        data = {}

        timeframes = {
            '10min': None,  # Will be resampled from 1hr
            '1hr': '1h',
            '4hr': None,    # Will be resampled from 1hr
            'daily': '1d',
            'weekly': '1wk'
        }

        # First download the base timeframes
        for name, interval in timeframes.items():
            if interval is not None:  # Skip resampled timeframes for now
                try:
                    logger.info(f"  Downloading {name} ({interval})...")
                    df = yf.download(symbol, period=period, interval=interval, progress=False)
                    # Handle MultiIndex columns
                    if isinstance(df.columns, pd.MultiIndex):
                        df.columns = df.columns.get_level_values(0).str.lower()
                    else:
                        df.columns = df.columns.str.lower()
                    data[name] = df
                    logger.info(f"  ✓ {name}: {len(df)} samples")
                except Exception as e:
                    logger.error(f"  ✗ Failed {name}: {e}")
                    return None

        # Then create resampled timeframes
        try:
            # Resample 1hr to 15min (simulating 10min)
            logger.info(f"  Resampling 1hr to 15min...")
            df_1hr = data['1hr']

            df_10min = pd.DataFrame()
            df_10min['open'] = df_1hr['open'].resample('15min').first()
            df_10min['high'] = df_1hr['high'].resample('15min').max()
            df_10min['low'] = df_1hr['low'].resample('15min').min()
            df_10min['close'] = df_1hr['close'].resample('15min').last()
            df_10min['volume'] = df_1hr['volume'].resample('15min').sum()
            df_10min = df_10min.dropna()

            data['10min'] = df_10min
            logger.info(f"  ✓ 10min: {len(df_10min)} samples")
        except Exception as e:
            logger.error(f"  ✗ Failed 10min: {e}")
            return None

        try:
            # Resample 1hr to 4hr
            logger.info(f"  Resampling 1hr to 4hr...")
            df_1hr = data['1hr']

            df_4hr = pd.DataFrame()
            df_4hr['open'] = df_1hr['open'].resample('4h').first()
            df_4hr['high'] = df_1hr['high'].resample('4h').max()
            df_4hr['low'] = df_1hr['low'].resample('4h').min()
            df_4hr['close'] = df_1hr['close'].resample('4h').last()
            df_4hr['volume'] = df_1hr['volume'].resample('4h').sum()
            df_4hr = df_4hr.dropna()

            data['4hr'] = df_4hr
            logger.info(f"  ✓ 4hr: {len(df_4hr)} samples")
        except Exception as e:
            logger.error(f"  ✗ Failed 4hr: {e}")
            return None

        return data

    def create_folds(self, df_4hr: pd.DataFrame) -> List[Dict]:
        """Create walk-forward folds."""
        total_samples = len(df_4hr)
        fold_size = total_samples // self.n_folds

        folds = []

        for i in range(self.n_folds):
            fold_start = i * fold_size
            fold_end = min((i + 1) * fold_size, total_samples)

            if fold_end - fold_start < 50:
                continue

            train_end = fold_start + int((fold_end - fold_start) * self.train_size)

            fold = {
                'fold_num': i + 1,
                'train_start': fold_start,
                'train_end': train_end,
                'test_start': train_end,
                'test_end': fold_end,
                'train_size': train_end - fold_start,
                'test_size': fold_end - train_end
            }

            folds.append(fold)

        logger.info(f"\nCreated {len(folds)} folds")
        return folds

    def align_timeframes(self, data: Dict, 
                        train_idx_4hr: pd.Index,
                        test_idx_4hr: pd.Index) -> Dict:
        """Align all timeframes to 4hr indices."""
        splits = {}

        train_start = train_idx_4hr[0]
        train_end = train_idx_4hr[-1]
        test_start = test_idx_4hr[0]
        test_end = test_idx_4hr[-1]

        for name, df in data.items():
            # Skip empty dataframes
            if len(df) == 0:
                splits[f'{name}_train'] = df
                splits[f'{name}_test'] = df
                continue
                
            # Ensure timezone consistency
            if df.index.tz is not None and train_start.tz is None:
                train_start = train_start.tz_localize(df.index.tz)
                train_end = train_end.tz_localize(df.index.tz)
                test_start = test_start.tz_localize(df.index.tz)
                test_end = test_end.tz_localize(df.index.tz)
            elif df.index.tz is None and train_start.tz is not None:
                train_start = train_start.tz_localize(None)
                train_end = train_end.tz_localize(None)
                test_start = test_start.tz_localize(None)
                test_end = test_end.tz_localize(None)
            
            train_mask = (df.index >= train_start) & (df.index <= train_end)
            test_mask = (df.index >= test_start) & (df.index <= test_end)

            splits[f'{name}_train'] = df[train_mask]
            splits[f'{name}_test'] = df[test_mask]

        return splits

    def validate_fold(self, fold: Dict, data: Dict) -> Dict:
        """Validate a single fold with OPTIMIZED parameters."""
        fold_num = fold['fold_num']
        logger.info(f"\n{'='*80}")
        logger.info(f"FOLD {fold_num} (OPTIMIZED PARAMETERS)")
        logger.info(f"{'='*80}")

        # Get 4hr indices
        df_4hr = data['4hr']
        train_idx = df_4hr.index[fold['train_start']:fold['train_end']]
        test_idx = df_4hr.index[fold['test_start']:fold['test_end']]

        # Align timeframes
        splits = self.align_timeframes(data, train_idx, test_idx)

        # Train with OPTIMIZED parameters
        logger.info(f"Training with OPTIMIZED parameters...")
        logger.info(f"  max_depth: {self.xgb_params.get('max_depth')}")
        logger.info(f"  learning_rate: {self.xgb_params.get('learning_rate')}")
        logger.info(f"  n_estimators: {self.xgb_params.get('n_estimators')}")

        ensemble = CustomTradingEnsemble(xgb_params=self.xgb_params)

        try:
            ensemble.train(
                df_10min=splits['10min_train'],
                df_1hr=splits['1hr_train'],
                df_4hr=splits['4hr_train'],
                df_daily=splits['daily_train'],
                df_weekly=splits['weekly_train']
            )
        except Exception as e:
            logger.error(f"Training failed: {e}")
            return {
                'fold_num': fold_num,
                'accuracy': 0.0,
                'error': str(e)
            }

        # Test
        logger.info(f"Testing on {len(test_idx)} samples...")

        try:
            results = ensemble.evaluate(
                df_10min=splits['10min_test'],
                df_1hr=splits['1hr_test'],
                df_4hr=splits['4hr_test'],
                df_daily=splits['daily_test'],
                df_weekly=splits['weekly_test']
            )

            accuracy = results['accuracy']
            logger.info(f"✓ Fold {fold_num} Accuracy: {accuracy*100:.2f}%")

            return {
                'fold_num': fold_num,
                'accuracy': accuracy,
                'train_size': fold['train_size'],
                'test_size': fold['test_size']
            }

        except Exception as e:
            logger.error(f"Testing failed: {e}")
            return {
                'fold_num': fold_num,
                'accuracy': 0.0,
                'error': str(e)
            }

    def run_validation(self, symbol: str) -> pd.DataFrame:
        """Run optimized walk-forward validation."""
        print("="*80)
        print("OPTIMIZED WALK-FORWARD VALIDATION")
        print("="*80)
        print(f"\nSymbol: {symbol}")
        print(f"Strategy: Your Custom Multi-Timeframe System")
        print(f"Parameters: OPTIMIZED (from tuning)")
        print(f"Folds: {self.n_folds}")
        print()

        # Download data
        data = self.download_data(symbol)
        if data is None:
            print("✗ Failed to download data")
            return None

        # Create folds
        folds = self.create_folds(data['4hr'])

        # Validate each fold
        fold_results = []

        for fold in folds:
            result = self.validate_fold(fold, data)
            fold_results.append(result)

        # Results DataFrame
        results_df = pd.DataFrame(fold_results)

        # Summary
        print("\n" + "="*80)
        print("OPTIMIZED WALK-FORWARD RESULTS")
        print("="*80)

        valid_results = results_df[results_df['accuracy'] > 0]

        if len(valid_results) == 0:
            print("\n✗ No valid results")
            return results_df

        mean_acc = valid_results['accuracy'].mean()
        std_acc = valid_results['accuracy'].std()
        min_acc = valid_results['accuracy'].min()
        max_acc = valid_results['accuracy'].max()

        print(f"\nPerformance Statistics:")
        print(f"  Mean Accuracy: {mean_acc*100:.2f}% ± {std_acc*100:.2f}%")
        print(f"  Range: {min_acc*100:.2f}% to {max_acc*100:.2f}%")
        print(f"  Valid Folds: {len(valid_results)}/{len(results_df)}")

        print(f"\nPer-Fold Results:")
        for _, row in valid_results.iterrows():
            print(f"  Fold {row['fold_num']}: {row['accuracy']*100:.2f}%")

        # Comparison to defaults
        print("\n" + "="*80)
        print("IMPROVEMENT ANALYSIS")
        print("="*80)

        print(f"\nDefault Parameters: 49.17% ± 7.81%")
        print(f"Optimized Parameters: {mean_acc*100:.2f}% ± {std_acc*100:.2f}%")

        improvement = (mean_acc - 0.4917) * 100
        print(f"\nImprovement: {improvement:+.2f} percentage points")

        # Success criteria
        print("\n" + "="*80)
        print("SUCCESS CRITERIA")
        print("="*80)

        target = 0.54

        if mean_acc >= target:
            print(f"\n🎉🎉🎉 SUCCESS: {mean_acc*100:.2f}% >= {target*100}%")
            print("\n🚀 Your custom system is PRODUCTION READY!")
            print("\nNext Steps:")
            print("  1. Review results and feature importance")
            print("  2. Deploy to shadow mode: python shadow_mode_deployment.py")
            print("  3. Monitor for 3-6 weeks before live trading")
        else:
            gap = (target - mean_acc) * 100
            print(f"\n⚠️  Close: {mean_acc*100:.2f}% (need {gap:.2f}% more)")

            if mean_acc >= 0.52:
                print("\n   Very close! Options:")
                print("   1. More aggressive feature selection")
                print("   2. Ensemble with multiple models")
                print("   3. Deploy at current accuracy (52%+ is tradeable)")
            else:
                print("\n   Suggestions:")
                print("   1. Review feature importance")
                print("   2. Add regime detection")
                print("   3. Test on different stocks")

        # Consistency check
        if std_acc < 0.08:
            print(f"\n✓ Consistency: Excellent ({std_acc*100:.2f}% std)")
        else:
            print(f"\n⚠️  Consistency: Variable ({std_acc*100:.2f}% std)")

        print("\n" + "="*80)

        # Save results
        results_file = f'walkforward_optimized_{symbol}.csv'
        results_df.to_csv(results_file, index=False)
        print(f"\n💾 Results saved to: {results_file}")

        return results_df


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Optimized walk-forward validation for custom system'
    )
    parser.add_argument(
        '--symbol', type=str, default='TSM',
        help='Stock symbol'
    )
    parser.add_argument(
        '--folds', type=int, default=10,
        help='Number of folds'
    )

    args = parser.parse_args()

    # Load best parameters
    best_params = load_best_params(args.symbol)

    print("\nUsing parameters:")
    for key, value in best_params.items():
        if key not in ['objective', 'eval_metric', 'random_state']:
            print(f"  {key}: {value}")
    print()

    # Run validation
    validator = OptimizedWalkForwardValidator(
        n_folds=args.folds,
        xgb_params=best_params
    )

    results = validator.run_validation(args.symbol)

    if results is not None:
        print("\n✓ Optimized walk-forward validation complete!")
    else:
        print("\n✗ Validation failed")


if __name__ == "__main__":
    main()
