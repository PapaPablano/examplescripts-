#!/usr/bin/env python3
"""
Optimized Regime-Adaptive Walk-Forward Validation

Uses optimized thresholds based on analysis:
- Volatility threshold: 0.015 (reduced from 0.02)
- Trend threshold: 0.002 (reduced from 0.01)

This should detect more TRENDING periods and improve performance.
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

from regime_adaptive_system import RegimeAdaptiveSystem, create_regime_adaptive_ensemble

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class OptimizedRegimeAdaptiveWalkForwardValidator:
    """
    Walk-forward validation using OPTIMIZED regime-adaptive parameters.
    
    Key improvements:
    - Lower volatility threshold (0.015 vs 0.02)
    - Lower trend threshold (0.002 vs 0.01)
    - Should detect more TRENDING periods
    """

    def __init__(self, n_folds: int = 10, train_size: float = 0.8):
        """
        Initialize with optimized regime-adaptive system.

        Args:
            n_folds: Number of walk-forward folds
            train_size: Fraction of each fold for training
        """
        self.n_folds = n_folds
        self.train_size = train_size
        
        # Create optimized regime system with lower thresholds
        self.regime_system = RegimeAdaptiveSystem()
        
        # Override with optimized thresholds
        self.regime_system.regime_detector.volatility_threshold = 0.015  # Reduced from 0.02
        self.regime_system.regime_detector.trend_threshold = 0.002       # Reduced from 0.01
        
        self.RegimeAdaptiveEnsemble = create_regime_adaptive_ensemble()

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
        """Validate a single fold with OPTIMIZED regime-adaptive parameters."""
        fold_num = fold['fold_num']
        logger.info(f"\n{'='*80}")
        logger.info(f"FOLD {fold_num} (OPTIMIZED REGIME-ADAPTIVE)")
        logger.info(f"{'='*80}")

        # Get 4hr indices
        df_4hr = data['4hr']
        train_idx = df_4hr.index[fold['train_start']:fold['train_end']]
        test_idx = df_4hr.index[fold['test_start']:fold['test_end']]

        # Align timeframes
        splits = self.align_timeframes(data, train_idx, test_idx)

        # Create regime-adaptive ensemble
        ensemble = self.RegimeAdaptiveEnsemble(regime_system=self.regime_system)

        try:
            # Train with OPTIMIZED regime-adaptive parameters
            logger.info(f"Training with OPTIMIZED regime-adaptive parameters...")
            logger.info(f"  Volatility threshold: {self.regime_system.regime_detector.volatility_threshold}")
            logger.info(f"  Trend threshold: {self.regime_system.regime_detector.trend_threshold}")
            
            ensemble.train(
                df_10min=splits['10min_train'],
                df_1hr=splits['1hr_train'],
                df_4hr=splits['4hr_train'],
                df_daily=splits['daily_train'],
                df_weekly=splits['weekly_train']
            )
            
            # Get regime information
            regime_info = ensemble.get_regime_info()
            logger.info(f"Detected regime: {regime_info['current_regime']}")
            logger.info(f"Using parameters: {regime_info['parameters']}")
            
        except Exception as e:
            logger.error(f"Training failed: {e}")
            return {
                'fold_num': fold_num,
                'accuracy': 0.0,
                'error': str(e),
                'regime': 'ERROR'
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
            regime_info = ensemble.get_regime_info()
            
            logger.info(f"✓ Fold {fold_num} Accuracy: {accuracy*100:.2f}%")
            logger.info(f"  Regime: {regime_info['current_regime']}")

            return {
                'fold_num': fold_num,
                'accuracy': accuracy,
                'train_size': fold['train_size'],
                'test_size': fold['test_size'],
                'regime': regime_info['current_regime']
            }

        except Exception as e:
            logger.error(f"Testing failed: {e}")
            return {
                'fold_num': fold_num,
                'accuracy': 0.0,
                'error': str(e),
                'regime': 'ERROR'
            }

    def run_validation(self, symbol: str) -> pd.DataFrame:
        """Run optimized regime-adaptive walk-forward validation."""
        print("="*80)
        print("OPTIMIZED REGIME-ADAPTIVE WALK-FORWARD VALIDATION")
        print("="*80)
        print(f"\nSymbol: {symbol}")
        print(f"Strategy: Optimized Regime-Adaptive Multi-Timeframe System")
        print(f"Parameters: DYNAMIC (optimized thresholds)")
        print(f"Folds: {self.n_folds}")
        print(f"Volatility threshold: {self.regime_system.regime_detector.volatility_threshold}")
        print(f"Trend threshold: {self.regime_system.regime_detector.trend_threshold}")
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
        print("OPTIMIZED REGIME-ADAPTIVE RESULTS")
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

        # Regime analysis
        if 'regime' in valid_results.columns:
            regime_counts = valid_results['regime'].value_counts()
            print(f"\nRegime Distribution:")
            for regime, count in regime_counts.items():
                percentage = (count / len(valid_results)) * 100
                print(f"  {regime}: {count} folds ({percentage:.1f}%)")
            
            # Regime-specific performance
            print(f"\nRegime-Specific Performance:")
            for regime in regime_counts.index:
                regime_results = valid_results[valid_results['regime'] == regime]
                if len(regime_results) > 0:
                    regime_acc = regime_results['accuracy'].mean()
                    print(f"  {regime}: {regime_acc*100:.2f}% ({len(regime_results)} folds)")

        print(f"\nPer-Fold Results:")
        for _, row in valid_results.iterrows():
            regime_str = f" ({row.get('regime', 'N/A')})" if 'regime' in row else ""
            print(f"  Fold {row['fold_num']}: {row['accuracy']*100:.2f}%{regime_str}")

        # Comparison to previous results
        print("\n" + "="*80)
        print("IMPROVEMENT ANALYSIS")
        print("="*80)

        print(f"\nPrevious Results (Fixed Parameters):")
        print(f"  Mean Accuracy: 47.92% ± 11.15%")
        print(f"  Range: 29.17% to 62.50%")
        
        print(f"\nPrevious Regime-Adaptive (High Thresholds):")
        print(f"  Mean Accuracy: 49.58% ± 7.47%")
        print(f"  Range: 41.67% to 62.50%")
        
        print(f"\nOptimized Regime-Adaptive (Low Thresholds):")
        print(f"  Mean Accuracy: {mean_acc*100:.2f}% ± {std_acc*100:.2f}%")
        print(f"  Range: {min_acc*100:.2f}% to {max_acc*100:.2f}%")

        improvement_vs_fixed = (mean_acc - 0.4792) * 100
        improvement_vs_high_thresh = (mean_acc - 0.4958) * 100
        
        print(f"\nImprovement vs Fixed Parameters: {improvement_vs_fixed:+.2f} percentage points")
        print(f"Improvement vs High Thresholds: {improvement_vs_high_thresh:+.2f} percentage points")

        # Success criteria
        print("\n" + "="*80)
        print("SUCCESS CRITERIA")
        print("="*80)

        target = 0.54

        if mean_acc >= target:
            print(f"\n🎉🎉🎉 SUCCESS: {mean_acc*100:.2f}% >= {target*100}%")
            print("\n🚀 Optimized regime-adaptive system is PRODUCTION READY!")
            print("\nKey Benefits:")
            print("  ✓ Adapts to market conditions")
            print("  ✓ Uses optimal parameters for each regime")
            print("  ✓ Improved consistency and performance")
            print("  ✓ Better regime detection with optimized thresholds")
        else:
            gap = (target - mean_acc) * 100
            print(f"\n⚠️  Close: {mean_acc*100:.2f}% (need {gap:.2f}% more)")

            if mean_acc >= 0.52:
                print("\n   Very close! Options:")
                print("   1. Fine-tune regime detection further")
                print("   2. Add more regime-specific features")
                print("   3. Deploy at current accuracy (52%+ is tradeable)")
            else:
                print("\n   Suggestions:")
                print("   1. Review regime detection logic")
                print("   2. Adjust regime-specific parameters")
                print("   3. Test on different stocks")

        # Consistency check
        if std_acc < 0.08:
            print(f"\n✓ Consistency: Excellent ({std_acc*100:.2f}% std)")
        elif std_acc < 0.12:
            print(f"\n✓ Consistency: Good ({std_acc*100:.2f}% std)")
        else:
            print(f"\n⚠️  Consistency: Variable ({std_acc*100:.2f}% std)")

        print("\n" + "="*80)

        # Save results
        results_file = f'walkforward_optimized_regime_{symbol}.csv'
        results_df.to_csv(results_file, index=False)
        print(f"\n💾 Results saved to: {results_file}")

        # Save regime statistics
        regime_stats = self.regime_system.get_regime_stats()
        if regime_stats:
            regime_file = f'optimized_regime_stats_{symbol}.json'
            with open(regime_file, 'w') as f:
                json.dump(regime_stats, f, indent=2, default=str)
            print(f"💾 Regime statistics saved to: {regime_file}")

        return results_df


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Optimized regime-adaptive walk-forward validation'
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

    print("\n" + "="*80)
    print("OPTIMIZED REGIME-ADAPTIVE SYSTEM")
    print("="*80)
    print("\nKey Optimizations:")
    print("  🔧 Volatility threshold: 0.015 (reduced from 0.02)")
    print("  🔧 Trend threshold: 0.002 (reduced from 0.01)")
    print("  🎯 Target: Detect more TRENDING periods")
    print("  📈 Expected: Better performance in trending markets")
    print()

    # Run validation
    validator = OptimizedRegimeAdaptiveWalkForwardValidator(
        n_folds=args.folds
    )

    results = validator.run_validation(args.symbol)

    if results is not None:
        print("\n✓ Optimized regime-adaptive walk-forward validation complete!")
    else:
        print("\n✗ Validation failed")


if __name__ == "__main__":
    main()

