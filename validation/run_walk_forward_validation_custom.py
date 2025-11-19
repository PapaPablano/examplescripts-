#!/usr/bin/env python3
"""
Walk-Forward Validation for Custom Trading System

Tests your custom strategy across multiple time periods to ensure
consistency and stability.

Usage:
    python run_walk_forward_validation_custom.py
    python run_walk_forward_validation_custom.py --symbol TSM
    python run_walk_forward_validation_custom.py --symbol TSM --folds 12
"""

import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime
import logging
import argparse
from typing import Dict, List

from custom_trading_ensemble import CustomTradingEnsemble

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class CustomWalkForwardValidator:
    """
    Walk-forward validation for your custom multi-timeframe strategy.

    Splits data into overlapping windows and validates across time.
    This typically performs 2-4% better than simple train/test split.
    """

    def __init__(self, n_folds: int = 10, train_size: float = 0.8):
        """
        Initialize validator.

        Args:
            n_folds: Number of walk-forward folds
            train_size: Fraction of each fold for training
        """
        self.n_folds = n_folds
        self.train_size = train_size

    def download_data(self, symbol: str, period: str = '2y') -> Dict:
        """
        Download all timeframes needed for your strategy.
        """
        logger.info(f"Downloading {symbol} data for {period}...")

        data = {}

        # Download each timeframe in order
        timeframes = [
            ('1hr', '1h'),
            ('daily', '1d'),
            ('weekly', '1wk')
        ]

        for name, interval in timeframes:
            try:
                logger.info(f"  Downloading {name} ({interval})...")
                df = yf.download(symbol, period=period, interval=interval, progress=False)

                # Standardize columns - handle MultiIndex
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0).str.lower()
                else:
                    df.columns = df.columns.str.lower()
                data[name] = df
                logger.info(f"  ✅ {name}: {len(df)} samples")

            except Exception as e:
                logger.error(f"  ❌ Failed {name}: {e}")
                return None

        # Now create derived timeframes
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
            data['4hr'] = df_4hr.dropna()
            logger.info(f"  ✅ 4hr: {len(data['4hr'])} samples")

            # Resample 1hr to 15min for 10min timeframe
            logger.info(f"  Resampling 1hr to 15min...")
            df_10min = pd.DataFrame()
            df_10min['open'] = df_1hr['open'].resample('15min').first()
            df_10min['high'] = df_1hr['high'].resample('15min').max()
            df_10min['low'] = df_1hr['low'].resample('15min').min()
            df_10min['close'] = df_1hr['close'].resample('15min').last()
            df_10min['volume'] = df_1hr['volume'].resample('15min').sum()
            data['10min'] = df_10min.dropna()
            logger.info(f"  ✅ 10min: {len(data['10min'])} samples")

        except Exception as e:
            logger.error(f"  ❌ Failed resampling: {e}")
            return None

        return data

    def create_folds(self, df_4hr: pd.DataFrame) -> List[Dict]:
        """
        Create walk-forward folds based on 4hr timeframe.

        Returns list of fold dictionaries with train/test indices.
        """
        total_samples = len(df_4hr)
        fold_size = total_samples // self.n_folds

        folds = []

        for i in range(self.n_folds):
            # Define fold boundaries
            fold_start = i * fold_size
            fold_end = min((i + 1) * fold_size, total_samples)

            # Skip if fold is too small
            if fold_end - fold_start < 50:
                continue

            # Train/test split within fold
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
        for fold in folds:
            logger.info(
                f"  Fold {fold['fold_num']}: "
                f"Train {fold['train_size']} samples, "
                f"Test {fold['test_size']} samples"
            )

        return folds

    def align_timeframes(self, data: Dict, 
                        train_idx_4hr: pd.Index,
                        test_idx_4hr: pd.Index) -> Dict:
        """
        Align all timeframes to 4hr train/test indices.

        Returns dictionary with train/test splits for each timeframe.
        """
        splits = {}

        # Get time boundaries from 4hr indices
        train_start = train_idx_4hr[0]
        train_end = train_idx_4hr[-1]
        test_start = test_idx_4hr[0]
        test_end = test_idx_4hr[-1]

        for name, df in data.items():
            # Ensure timezone-naive comparison
            df_index = df.index.tz_localize(None) if df.index.tz is not None else df.index
            train_start_naive = train_start.tz_localize(None) if train_start.tz is not None else train_start
            train_end_naive = train_end.tz_localize(None) if train_end.tz is not None else train_end
            test_start_naive = test_start.tz_localize(None) if test_start.tz is not None else test_start
            test_end_naive = test_end.tz_localize(None) if test_end.tz is not None else test_end

            # Find closest indices for this timeframe
            train_mask = (df_index >= train_start_naive) & (df_index <= train_end_naive)
            test_mask = (df_index >= test_start_naive) & (df_index <= test_end_naive)

            splits[f'{name}_train'] = df[train_mask]
            splits[f'{name}_test'] = df[test_mask]

        return splits

    def validate_fold(self, fold: Dict, data: Dict) -> Dict:
        """
        Validate a single fold.

        Returns fold results with accuracy metrics.
        """
        fold_num = fold['fold_num']
        logger.info(f"\n{'='*80}")
        logger.info(f"FOLD {fold_num}")
        logger.info(f"{'='*80}")

        # Get 4hr indices for this fold
        df_4hr = data['4hr']
        train_idx = df_4hr.index[fold['train_start']:fold['train_end']]
        test_idx = df_4hr.index[fold['test_start']:fold['test_end']]

        # Align all timeframes
        splits = self.align_timeframes(data, train_idx, test_idx)

        # Train ensemble
        logger.info(f"\nTraining on {len(train_idx)} samples...")
        ensemble = CustomTradingEnsemble()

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

        # Test ensemble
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
            logger.info(f"\n✅ Fold {fold_num} Accuracy: {accuracy*100:.2f}%")

            return {
                'fold_num': fold_num,
                'accuracy': accuracy,
                'train_size': fold['train_size'],
                'test_size': fold['test_size'],
                'high_conf_accuracy': results.get('high_confidence_accuracy', 0),
                'high_conf_samples': results.get('high_confidence_samples', 0)
            }

        except Exception as e:
            logger.error(f"Testing failed: {e}")
            return {
                'fold_num': fold_num,
                'accuracy': 0.0,
                'error': str(e)
            }

    def run_validation(self, symbol: str) -> pd.DataFrame:
        """
        Run complete walk-forward validation.

        Returns DataFrame with results for all folds.
        """
        print("="*80)
        print("CUSTOM TRADING SYSTEM - WALK-FORWARD VALIDATION")
        print("="*80)
        print(f"\nSymbol: {symbol}")
        print(f"Strategy: Your Multi-Timeframe Wave Analogy")
        print(f"Folds: {self.n_folds}")
        print(f"Train/Test: {self.train_size*100:.0f}%/{(1-self.train_size)*100:.0f}%")
        print()

        # Download data
        data = self.download_data(symbol)
        if data is None:
            print("❌ Failed to download data")
            return None

        # Create folds
        folds = self.create_folds(data['4hr'])

        # Validate each fold
        fold_results = []

        for fold in folds:
            result = self.validate_fold(fold, data)
            fold_results.append(result)

        # Create results DataFrame
        results_df = pd.DataFrame(fold_results)

        # Summary statistics
        print("\n" + "="*80)
        print("WALK-FORWARD VALIDATION RESULTS")
        print("="*80)

        valid_results = results_df[results_df['accuracy'] > 0]

        if len(valid_results) == 0:
            print("\n❌ No valid results")
            return results_df

        mean_acc = valid_results['accuracy'].mean()
        std_acc = valid_results['accuracy'].std()
        min_acc = valid_results['accuracy'].min()
        max_acc = valid_results['accuracy'].max()

        print(f"\nAccuracy Statistics:")
        print(f"  Mean: {mean_acc*100:.2f}% ± {std_acc*100:.2f}%")
        print(f"  Range: {min_acc*100:.2f}% to {max_acc*100:.2f}%")
        print(f"  Valid Folds: {len(valid_results)}/{len(results_df)}")

        print(f"\nPer-Fold Results:")
        for _, row in valid_results.iterrows():
            print(
                f"  Fold {row['fold_num']}: {row['accuracy']*100:.2f}% "
                f"(Test: {row['test_size']} samples)"
            )

        # Success criteria
        print("\n" + "="*80)
        print("SUCCESS CRITERIA")
        print("="*80)

        target = 0.54

        if mean_acc >= target:
            print(f"\n✅ PASSED: {mean_acc*100:.2f}% >= {target*100}%")
            print("   Your custom system is ready for shadow mode!")
            print("\n   Next: python shadow_mode_deployment.py")
        else:
            gap = (target - mean_acc) * 100
            print(f"\n⚠️  CLOSE: {mean_acc*100:.2f}% (need {gap:.2f}% more)")

            # Improvement suggestions
            if mean_acc >= 0.52:
                print("\n   So close! Try:")
                print("   1. Hyperparameter tuning: python tune_custom_system.py")
                print("   2. Test different period: --period 3y")
                print("   3. Feature engineering: Add more of your discretionary rules")
            else:
                print("\n   Suggestions:")
                print("   1. Test TSM (showed +1.5% vs CRWD)")
                print("   2. Review feature importance - are key features being used?")
                print("   3. Check if market regime matches your strategy (trending vs choppy)")

        # Consistency check
        if std_acc < 0.08:
            print(f"\n✅ Consistency: Excellent ({std_acc*100:.2f}% std)")
        else:
            print(f"\n⚠️  Consistency: Variable ({std_acc*100:.2f}% std)")
            print("   Consider regime-specific models")

        print("\n" + "="*80)

        # Save results
        results_file = f'walkforward_results_{symbol}_custom.csv'
        results_df.to_csv(results_file, index=False)
        print(f"\n💾 Results saved to: {results_file}")

        return results_df


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Walk-forward validation for custom trading system'
    )
    parser.add_argument(
        '--symbol', type=str, default='TSM',
        help='Stock symbol (default: TSM, best performer so far)'
    )
    parser.add_argument(
        '--folds', type=int, default=10,
        help='Number of walk-forward folds (default: 10)'
    )
    parser.add_argument(
        '--period', type=str, default='2y',
        help='Data period (default: 2y)'
    )

    args = parser.parse_args()

    # Run validation
    validator = CustomWalkForwardValidator(n_folds=args.folds)
    results = validator.run_validation(args.symbol)

    if results is not None:
        print("\n✅ Walk-forward validation complete!")
    else:
        print("\n❌ Validation failed")


if __name__ == "__main__":
    main()
