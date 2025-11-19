#!/usr/bin/env python3
"""
Walk-Forward Validation for Multi-Timeframe KDJ Ensemble

Simplified version specifically designed to test the multi-timeframe KDJ ensemble
across different time periods to verify stability and generalization.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import logging
from datetime import datetime
from typing import Dict, List, Tuple, Optional
import json
import warnings
warnings.filterwarnings('ignore')

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

try:
    from multi_timeframe_ensemble_kdj import MultiTimeframeKDJEnsemble
    from multi_timeframe_ensemble_advanced import MultiTimeframeAdvancedEnsemble
    from multi_timeframe_ensemble_selective import MultiTimeframeSelectiveEnsemble
    from main_production_system.core.advanced_directional_features import AdvancedDirectionalFeatures
    ENSEMBLE_AVAILABLE = True
except ImportError:
    logger.warning("Multi-timeframe ensembles not available")
    ENSEMBLE_AVAILABLE = False


class SimpleWalkForwardValidator:
    """
    Simplified walk-forward validator for multi-timeframe KDJ ensemble.

    Tests model stability across different time periods without complex
    dependencies on external validation libraries.
    """

    def __init__(self,
                 train_size: int = 1500,
                 test_size: int = 200,
                 step_size: int = 100,
                 timeframes: List[int] = [5, 20, 50, 200],
                 storage_path: str = "validation_results",
                 ensemble_type: str = "kdj"):
        """
        Initialize walk-forward validator.

        Args:
            train_size: Number of samples for training window
            test_size: Number of samples for testing window
            step_size: How many samples to step forward each fold
            timeframes: List of timeframes for ensemble
            storage_path: Directory to save validation results
            ensemble_type: Type of ensemble ('kdj' or 'advanced')
        """
        self.train_size = train_size
        self.test_size = test_size
        self.step_size = step_size
        self.timeframes = timeframes
        self.storage_path = Path(storage_path)
        self.ensemble_type = ensemble_type
        self.storage_path.mkdir(parents=True, exist_ok=True)

        logger.info(f"Initialized Walk-Forward Validator")
        logger.info(f"  Train size: {train_size}")
        logger.info(f"  Test size: {test_size}")
        logger.info(f"  Step size: {step_size}")
        logger.info(f"  Timeframes: {timeframes}")
        logger.info(f"  Ensemble type: {ensemble_type}")

    def validate(self,
                data: pd.DataFrame,
                ticker: str = 'UNKNOWN',
                save_results: bool = True) -> Dict:
        """
        Perform walk-forward validation on the dataset.

        Args:
            data: DataFrame with OHLCV data and KDJ features
            ticker: Stock ticker for tracking
            save_results: Whether to save results to disk

        Returns:
            Dictionary with comprehensive validation results
        """
        logger.info(f"\n{'='*80}")
        logger.info(f"WALK-FORWARD VALIDATION: {ticker}")
        logger.info(f"{'='*80}")
        logger.info(f"Total data points: {len(data)}")

        # Calculate number of folds
        n = len(data)
        if n < self.train_size + self.test_size:
            raise ValueError(
                f"Insufficient data: {n} points. "
                f"Need at least {self.train_size + self.test_size}"
            )

        max_folds = (n - self.train_size - self.test_size) // self.step_size + 1
        logger.info(f"Number of folds: {max_folds}\n")

        # Store results for each fold
        fold_results = []

        for fold in range(max_folds):
            logger.info(f"\nFold {fold+1}/{max_folds}")
            logger.info("-" * 80)

            # Define train/test windows
            train_end = self.train_size + (fold * self.step_size)
            test_start = train_end
            test_end = test_start + self.test_size

            if test_end > n:
                break

            train_data = data.iloc[:train_end].copy()
            test_data = data.iloc[test_start:test_end].copy()

            # Get date range for this fold
            test_start_date = test_data.index[0] if hasattr(test_data.index[0], 'strftime') else str(test_data.index[0])
            test_end_date = test_data.index[-1] if hasattr(test_data.index[-1], 'strftime') else str(test_data.index[-1])
            
            logger.info(f"Train window: 0 to {train_end} ({len(train_data)} samples)")
            logger.info(f"Test window: {test_start} to {test_end} ({len(test_data)} samples)")
            logger.info(f"Fold {fold+1}: {test_start_date} to {test_end_date}")

            try:
                # Run validation for this fold
                fold_result = self._validate_fold(
                    train_data, test_data, fold+1, ticker, test_start_date, test_end_date
                )
                fold_results.append(fold_result)

                # Print fold results
                logger.info(f"\nFold {fold+1} Results:")
                logger.info(f"  MAE: {fold_result['mae']:.4f}")
                logger.info(f"  RMSE: {fold_result['rmse']:.4f}")
                logger.info(f"  Directional Accuracy: {fold_result['directional_accuracy']:.2f}%")
                logger.info(f"  TF 20 Accuracy: {fold_result['tf_20_accuracy']:.2f}%")
                logger.info(f"  Regime: {fold_result['regime']}")

                # Failure analysis for poor performance
                if fold_result['directional_accuracy'] < 45:
                    self._analyze_failure(test_data, fold_result, fold+1)

            except Exception as e:
                logger.error(f"Error in fold {fold+1}: {e}")
                continue

        if not fold_results:
            raise RuntimeError("No successful validation folds")

        # Aggregate results
        summary = self._aggregate_results(fold_results, ticker)

        # Print summary
        self._print_summary(summary)

        # Save results
        if save_results:
            self._save_results(summary, ticker)

        return summary

    def _validate_fold(self,
                      train_data: pd.DataFrame,
                      test_data: pd.DataFrame,
                      fold_num: int,
                      ticker: str,
                      test_start_date: str,
                      test_end_date: str) -> Dict:
        """Validate a single fold."""

        # Prepare target
        if 'target' not in train_data.columns:
            train_data['target'] = train_data['close'].pct_change().shift(-1)
            test_data['target'] = test_data['close'].pct_change().shift(-1)

        # Drop NaN targets
        train_data = train_data.dropna(subset=['target'])
        test_data = test_data.dropna(subset=['target'])

        # Initialize ensemble based on type
        if self.ensemble_type == "advanced":
            ensemble = MultiTimeframeAdvancedEnsemble(
                timeframes=self.timeframes,
                model_dir=f"models/wfv_advanced_fold_{fold_num}"
            )
        elif self.ensemble_type == "selective":
            ensemble = MultiTimeframeSelectiveEnsemble(
                timeframes=self.timeframes,
                model_dir=f"models/wfv_selective_fold_{fold_num}"
            )
        else:  # kdj
            ensemble = MultiTimeframeKDJEnsemble(
                timeframes=self.timeframes,
                model_dir=f"models/wfv_kdj_fold_{fold_num}"
            )

        # Train ensemble
        logger.info("Training ensemble...")
        ensemble.train(train_data, target_col='target')

        # Detect regime
        returns = train_data['close'].pct_change().dropna()
        recent_vol = returns.tail(20).std()
        historical_vol = returns.std()
        vol_ratio = recent_vol / historical_vol if historical_vol > 0 else 1.0

        if vol_ratio > 1.8:
            regime = 'HIGH'
        elif vol_ratio > 1.2:
            regime = 'MEDIUM'
        else:
            regime = 'LOW'

        # Make predictions
        logger.info("Generating predictions...")
        predictions = []
        tf_20_predictions = []
        actual_values = []

        for i in range(len(test_data)):
            # Use data up to this point
            current_data = test_data.iloc[:i+1]

            # Get ensemble prediction
            result = ensemble.predict(
                current_data,
                regime=regime,
                method='optimal',
                return_details=True
            )

            predictions.append(result['ensemble_prediction'])

            # Get TF 20 prediction specifically
            if 20 in result.get('individual_predictions', {}):
                tf_20_predictions.append(result['individual_predictions'][20])
            else:
                tf_20_predictions.append(result['ensemble_prediction'])

            actual_values.append(test_data.iloc[i]['target'])

        predictions = np.array(predictions)
        tf_20_predictions = np.array(tf_20_predictions)
        actual_values = np.array(actual_values)

        # Calculate metrics
        errors = actual_values - predictions
        mae = float(np.mean(np.abs(errors)))
        rmse = float(np.sqrt(np.mean(errors ** 2)))

        # Directional accuracy (ensemble)
        pred_direction = np.sign(predictions)
        actual_direction = np.sign(actual_values)
        correct_direction = np.sum(pred_direction == actual_direction)
        directional_accuracy = (correct_direction / len(predictions)) * 100

        # TF 20 directional accuracy
        tf_20_direction = np.sign(tf_20_predictions)
        tf_20_correct = np.sum(tf_20_direction == actual_direction)
        tf_20_accuracy = (tf_20_correct / len(tf_20_predictions)) * 100

        return {
            'fold': fold_num,
            'ticker': ticker,
            'train_size': len(train_data),
            'test_size': len(test_data),
            'test_start_date': test_start_date,
            'test_end_date': test_end_date,
            'mae': mae,
            'rmse': rmse,
            'directional_accuracy': directional_accuracy,
            'tf_20_accuracy': tf_20_accuracy,
            'regime': regime,
            'vol_ratio': vol_ratio,
            'test_start': str(test_data.index[0]),
            'test_end': str(test_data.index[-1])
        }

    def _analyze_failure(self, test_data: pd.DataFrame, fold_result: Dict, fold_num: int):
        """Analyze why a fold performed poorly."""
        logger.warning(f"\n⚠️  FAILURE ANALYSIS - Fold {fold_num}")
        logger.warning(f"Directional Accuracy: {fold_result['directional_accuracy']:.2f}%")
        logger.warning(f"Regime: {fold_result['regime']}")
        logger.warning(f"Volatility Ratio: {fold_result['vol_ratio']:.2f}")
        
        # Check for unusual volatility
        returns = test_data['close'].pct_change().dropna()
        test_vol = returns.std()
        logger.warning(f"Test period volatility: {test_vol:.4f}")
        
        # Check for extreme moves
        max_move = returns.abs().max()
        logger.warning(f"Maximum single-period move: {max_move:.4f}")
        
        # Check for trend consistency
        price_change = (test_data['close'].iloc[-1] - test_data['close'].iloc[0]) / test_data['close'].iloc[0]
        logger.warning(f"Total price change: {price_change:.2%}")
        
        logger.warning("Consider investigating:")
        logger.warning("  - Was this during earnings season?")
        logger.warning("  - Any major news events?")
        logger.warning("  - Market regime shift?")
        logger.warning("  - Unusual volatility patterns?")

    def _aggregate_results(self, fold_results: List[Dict], ticker: str) -> Dict:
        """Aggregate results across all folds."""

        df = pd.DataFrame(fold_results)

        summary = {
            'ticker': ticker,
            'timestamp': datetime.now().isoformat(),
            'total_folds': len(fold_results),

            # Aggregated metrics
            'mean_mae': float(df['mae'].mean()),
            'std_mae': float(df['mae'].std()),
            'min_mae': float(df['mae'].min()),
            'max_mae': float(df['mae'].max()),

            'mean_rmse': float(df['rmse'].mean()),
            'std_rmse': float(df['rmse'].std()),

            'mean_directional_accuracy': float(df['directional_accuracy'].mean()),
            'std_directional_accuracy': float(df['directional_accuracy'].std()),
            'min_directional_accuracy': float(df['directional_accuracy'].min()),
            'max_directional_accuracy': float(df['directional_accuracy'].max()),

            'mean_tf_20_accuracy': float(df['tf_20_accuracy'].mean()),
            'std_tf_20_accuracy': float(df['tf_20_accuracy'].std()),

            # Regime distribution
            'low_regime_folds': int((df['regime'] == 'LOW').sum()),
            'medium_regime_folds': int((df['regime'] == 'MEDIUM').sum()),
            'high_regime_folds': int((df['regime'] == 'HIGH').sum()),

            # Best and worst folds
            'best_fold': int(df.loc[df['mae'].idxmin(), 'fold']),
            'best_mae': float(df['mae'].min()),
            'worst_fold': int(df.loc[df['mae'].idxmax(), 'fold']),
            'worst_mae': float(df['mae'].max()),

            # Detailed fold results
            'fold_results': fold_results,

            # Performance assessment
            'passes_54_accuracy_threshold': df['directional_accuracy'].mean() >= 54.0,
            'passes_no_fold_below_48': df['directional_accuracy'].min() >= 48.0,
            'consistent_performance': df['directional_accuracy'].std() <= 8.0,
            'tf_20_dominates': df['tf_20_accuracy'].mean() > df['directional_accuracy'].mean()
        }

        return summary

    def _print_summary(self, summary: Dict):
        """Print validation summary."""

        logger.info(f"\n\n{'='*80}")
        logger.info(f"WALK-FORWARD VALIDATION SUMMARY: {summary['ticker']}")
        logger.info(f"{'='*80}")
        logger.info(f"Total Folds: {summary['total_folds']}")
        logger.info(f"\nError Metrics:")
        logger.info(f"  Mean MAE: {summary['mean_mae']:.4f} ± {summary['std_mae']:.4f}")
        logger.info(f"  Range: {summary['min_mae']:.4f} to {summary['max_mae']:.4f}")
        logger.info(f"  Mean RMSE: {summary['mean_rmse']:.4f} ± {summary['std_rmse']:.4f}")

        logger.info(f"\nDirectional Accuracy:")
        logger.info(f"  Ensemble: {summary['mean_directional_accuracy']:.2f}% ± {summary['std_directional_accuracy']:.2f}%")
        logger.info(f"  Range: {summary['min_directional_accuracy']:.2f}% to {summary['max_directional_accuracy']:.2f}%")
        logger.info(f"  TF 20: {summary['mean_tf_20_accuracy']:.2f}% ± {summary['std_tf_20_accuracy']:.2f}%")

        logger.info(f"\nRegime Distribution:")
        logger.info(f"  Low Volatility: {summary['low_regime_folds']} folds")
        logger.info(f"  Medium Volatility: {summary['medium_regime_folds']} folds")
        logger.info(f"  High Volatility: {summary['high_regime_folds']} folds")

        logger.info(f"\nBest/Worst Folds:")
        logger.info(f"  Best: Fold #{summary['best_fold']} (MAE: {summary['best_mae']:.4f})")
        logger.info(f"  Worst: Fold #{summary['worst_fold']} (MAE: {summary['worst_mae']:.4f})")

        # Compare to single-test baseline (59% from your previous results)
        single_test_baseline = 59.0
        wfv_mean = summary['mean_directional_accuracy']
        tf_20_wfv = summary['mean_tf_20_accuracy']
        
        logger.info(f"\nComparison to Single-Test Baseline:")
        logger.info(f"  Single test (TF 20): {single_test_baseline:.1f}%")
        logger.info(f"  Walk-forward (TF 20): {tf_20_wfv:.1f}%")
        logger.info(f"  Difference: {tf_20_wfv - single_test_baseline:.1f}%")
        logger.info(f"  Walk-forward (Ensemble): {wfv_mean:.1f}%")

        logger.info(f"\nPerformance Assessment:")
        logger.info(f"  ✓ Meets 54% accuracy threshold: {summary['passes_54_accuracy_threshold']}")
        logger.info(f"  ✓ No fold below 48%: {summary['passes_no_fold_below_48']}")
        logger.info(f"  ✓ Consistent (std ≤ 8%): {summary['consistent_performance']}")
        logger.info(f"  ✓ TF 20 dominates: {summary['tf_20_dominates']}")

        # Overall assessment
        all_pass = (
            summary['passes_54_accuracy_threshold'] and
            summary['passes_no_fold_below_48'] and
            summary['consistent_performance']
        )

        logger.info(f"\n{'='*80}")
        if all_pass:
            logger.info("✅ VALIDATION PASSED - System is stable and ready for production")
        else:
            logger.info("❌ VALIDATION CONCERNS - Review results before production")
        logger.info(f"{'='*80}\n")

    def _save_results(self, summary: Dict, ticker: str):
        """Save validation results to disk."""

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Save detailed results
        results_file = self.storage_path / f"{ticker}_{timestamp}_wfv_results.json"
        
        # Convert non-serializable objects to strings for JSON serialization
        summary_copy = summary.copy()
        
        # Convert all numpy types and timestamps in the main summary
        for key, value in summary_copy.items():
            if hasattr(value, 'strftime'):  # Check if it's a timestamp
                summary_copy[key] = str(value)
            elif isinstance(value, (np.integer, np.floating)):
                summary_copy[key] = float(value)
            elif isinstance(value, np.bool_):
                summary_copy[key] = bool(value)
        
        # Convert fold results
        for fold_result in summary_copy.get('fold_results', []):
            for key, value in fold_result.items():
                if hasattr(value, 'strftime'):  # Check if it's a timestamp
                    fold_result[key] = str(value)
                elif isinstance(value, (np.integer, np.floating)):
                    fold_result[key] = float(value)
                elif isinstance(value, np.bool_):
                    fold_result[key] = bool(value)
        
        with open(results_file, 'w') as f:
            json.dump(summary_copy, f, indent=2)

        logger.info(f"✅ Saved results to: {results_file}")

        # Save summary CSV
        summary_data = {
            'ticker': summary['ticker'],
            'timestamp': summary['timestamp'],
            'total_folds': summary['total_folds'],
            'mean_mae': summary['mean_mae'],
            'std_mae': summary['std_mae'],
            'mean_directional_accuracy': summary['mean_directional_accuracy'],
            'std_directional_accuracy': summary['std_directional_accuracy'],
            'mean_tf_20_accuracy': summary['mean_tf_20_accuracy'],
            'passes_validation': (
                summary['passes_54_accuracy_threshold'] and
                summary['passes_no_fold_below_48'] and
                summary['consistent_performance']
            )
        }

        summary_file = self.storage_path / "wfv_summary_history.csv"

        if summary_file.exists():
            df = pd.read_csv(summary_file)
            df = pd.concat([df, pd.DataFrame([summary_data])], ignore_index=True)
        else:
            df = pd.DataFrame([summary_data])

        df.to_csv(summary_file, index=False)
        logger.info(f"✅ Updated summary history: {summary_file}")


def main(data_file: str, ticker: str = None, ensemble_type: str = "kdj"):
    """Main execution function."""

    print("="*80)
    if ensemble_type == "advanced":
        print("MULTI-TIMEFRAME ADVANCED ENSEMBLE - WALK-FORWARD VALIDATION")
    elif ensemble_type == "selective":
        print("MULTI-TIMEFRAME SELECTIVE ENSEMBLE - WALK-FORWARD VALIDATION")
    else:
        print("MULTI-TIMEFRAME KDJ ENSEMBLE - WALK-FORWARD VALIDATION")
    print("="*80)
    print()

    # Load data
    print(f"Loading data from: {data_file}")
    data = pd.read_csv(data_file)

    if 'timestamp' in data.columns:
        data['timestamp'] = pd.to_datetime(data['timestamp'])
        data = data.set_index('timestamp')

    # Determine ticker from filename if not provided
    if ticker is None:
        ticker = Path(data_file).stem.split('_')[0]

    print(f"Ticker: {ticker}")
    print(f"Total samples: {len(data)}")
    print(f"Date range: {data.index[0]} to {data.index[-1]}")
    print()

    # Check for required columns
    required_cols = ['open', 'high', 'low', 'close', 'volume']
    missing_cols = [col for col in required_cols if col not in data.columns]

    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")

    # Generate features based on ensemble type
    if 'kdj_k_5' not in data.columns:
        feature_engine = AdvancedDirectionalFeatures()
        
        if ensemble_type in ["advanced", "selective"]:
            print(f"Generating COMPLETE feature set (KDJ + Advanced) for {ensemble_type} ensemble...")
            
            # 1. KDJ indicators
            kdj_features = feature_engine.create_multi_timeframe_kdj_indicators(data)
            data_with_kdj = pd.concat([data, kdj_features], axis=1)
            print(f"  - Generated {len(kdj_features.columns)} KDJ features")
            
            # 2. Consensus features
            consensus_features = feature_engine.create_multi_timeframe_kdj_consensus_features(data_with_kdj)
            data_with_consensus = pd.concat([data_with_kdj, consensus_features], axis=1)
            print(f"  - Generated {len(consensus_features.columns)} consensus features")
            
            # 3. ADVANCED FEATURES (THIS WAS MISSING!)
            advanced_features = feature_engine.create_advanced_directional_features(data_with_consensus)
            data = pd.concat([data_with_consensus, advanced_features], axis=1)
            print(f"  - Generated {len(advanced_features.columns)} advanced features")
            
            total_features = len(kdj_features.columns) + len(consensus_features.columns) + len(advanced_features.columns)
            print(f"Total features: {total_features}")
            
            if ensemble_type == "selective":
                print("  - Selective ensemble will use only top 40 features")
            
        else:  # kdj only
            print("Generating multi-timeframe KDJ features...")
            kdj_features = feature_engine.create_multi_timeframe_kdj_indicators(data)
            combined_df = pd.concat([data, kdj_features], axis=1)
            consensus_features = feature_engine.create_multi_timeframe_kdj_consensus_features(combined_df)
            data = pd.concat([data, kdj_features, consensus_features], axis=1)
            print(f"Generated {len(kdj_features.columns) + len(consensus_features.columns)} KDJ features")

    # Initialize validator
    validator = SimpleWalkForwardValidator(
        train_size=1500,  # ~1.5 years of hourly data
        test_size=200,    # ~2 months of hourly data
        step_size=100,    # Roll forward by 1 month
        timeframes=[5, 20, 50, 200],
        ensemble_type=ensemble_type
    )

    # Run validation
    print("Starting walk-forward validation...")
    print()

    summary = validator.validate(data, ticker=ticker, save_results=True)

    print("\nValidation complete!")

    return summary


if __name__ == "__main__":
    import sys
    import argparse

    parser = argparse.ArgumentParser(description='Walk-Forward Validation for Multi-Timeframe Ensembles')
    parser.add_argument('data_file', help='Path to data file (CSV)')
    parser.add_argument('ticker', nargs='?', help='Stock ticker symbol')
    parser.add_argument('--ensemble', choices=['kdj', 'advanced', 'selective'], default='kdj',
                       help='Ensemble type: kdj (baseline), advanced (all features), or selective (top 40 features)')
    
    args = parser.parse_args()

    print(f"Ensemble type: {args.ensemble}")
    print()

    summary = main(args.data_file, args.ticker, args.ensemble)
