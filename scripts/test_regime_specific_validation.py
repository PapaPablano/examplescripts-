#!/usr/bin/env python3
"""
Enhanced Walk-Forward Validation with Regime-Specific Models

This script tests the regime-specific ensemble across multiple stocks and
compares performance against the baseline directional model.
"""

import sys
import logging
from pathlib import Path
import pandas as pd
import numpy as np
from datetime import datetime

# Add the main production system to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'main_production_system'))

from core.walk_forward_validation import WalkForwardValidator
from core.regime_specific_ensemble import RegimeSpecificEnsemble

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_walk_forward_data(ticker: str) -> pd.DataFrame:
    """Load data from the walk-foward-csv directory."""
    data_dir = Path('walk-foward-csv')
    
    # Find the CSV file for this ticker
    files = list(data_dir.glob(f'{ticker}*.csv'))
    if not files:
        raise FileNotFoundError(f"No data file found for {ticker}")
    
    file_path = files[0]
    logger.info(f"Loading {ticker} data from: {file_path}")
    
    df = pd.read_csv(file_path)
    
    # Standardize timestamp
    df['timestamp'] = pd.to_datetime(df['time'], unit='s')
    
    # Ensure we have OHLC data
    required_cols = ['open', 'high', 'low', 'close']
    if not all(col in df.columns for col in required_cols):
        raise ValueError(f"Missing required columns in {file_path}")
    
    # Sort by timestamp
    df = df.sort_values('timestamp').reset_index(drop=True)
    
    # Calculate basic statistics
    returns = df['close'].pct_change().dropna()
    volatility = returns.std() * np.sqrt(252)  # Annualized
    price_range = (df['close'].max() - df['close'].min()) / df['close'].mean()
    
    logger.info(f"✓ Loaded {len(df)} data points for {ticker}")
    logger.info(f"  Time Range: {df['timestamp'].min().strftime('%Y-%m-%d')} to {df['timestamp'].max().strftime('%Y-%m-%d')}")
    logger.info(f"  Price Range: ${df['close'].min():.2f} - ${df['close'].max():.2f}")
    logger.info(f"  Volatility: {volatility:.1%} (annualized)")
    logger.info(f"  Price Range %: {price_range:.1%}")
    
    return df


def create_engineered_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create engineered features for the data."""
    # Create a copy to avoid modifying original
    df = df.copy()
    
    # Basic technical indicators
    df['close_lag_1'] = df['close'].shift(1)
    df['close_lag_2'] = df['close'].shift(2)
    df['close_lag_5'] = df['close'].shift(5)
    df['close_lag_10'] = df['close'].shift(10)
    
    # Returns
    df['close_return_1'] = df['close'].pct_change(1)
    df['close_return_5'] = df['close'].pct_change(5)
    df['close_return_10'] = df['close'].pct_change(10)
    
    # Moving averages
    df['close_ma_5'] = df['close'].rolling(5).mean()
    df['close_ma_10'] = df['close'].rolling(10).mean()
    df['close_ma_20'] = df['close'].rolling(20).mean()
    
    # Standard deviations
    df['close_std_5'] = df['close'].rolling(5).std()
    df['close_std_10'] = df['close'].rolling(10).std()
    df['close_std_20'] = df['close'].rolling(20).std()
    
    # Volume moving averages
    if 'volume' in df.columns:
        df['volume_ma_5'] = df['volume'].rolling(5).mean()
        df['volume_ma_10'] = df['volume'].rolling(10).mean()
        df['volume_ma_20'] = df['volume'].rolling(20).mean()
    else:
        # Create dummy volume columns if not present
        df['volume'] = 1000000  # Default volume
        df['volume_ma_5'] = df['volume'].rolling(5).mean()
        df['volume_ma_10'] = df['volume'].rolling(10).mean()
        df['volume_ma_20'] = df['volume'].rolling(20).mean()
    
    # RSI
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['close_rsi_14'] = 100 - (100 / (1 + rs))
    
    # KDJ
    low_min = df['low'].rolling(window=9).min()
    high_max = df['high'].rolling(window=9).max()
    rsv = (df['close'] - low_min) / (high_max - low_min) * 100
    df['close_kdj_k'] = rsv.ewm(com=2).mean()
    df['close_kdj_d'] = df['close_kdj_k'].ewm(com=2).mean()
    df['close_kdj_j'] = 3 * df['close_kdj_k'] - 2 * df['close_kdj_d']
    
    # MACD
    exp1 = df['close'].ewm(span=12).mean()
    exp2 = df['close'].ewm(span=26).mean()
    df['close_macd'] = exp1 - exp2
    df['close_macd_signal'] = df['close_macd'].ewm(span=9).mean()
    
    # Bollinger Bands
    bb_middle = df['close'].rolling(20).mean()
    bb_std = df['close'].rolling(20).std()
    df['close_bollinger_upper'] = bb_middle + (bb_std * 2)
    df['close_bollinger_lower'] = bb_middle - (bb_std * 2)
    
    # Target (next period close)
    df['target'] = df['close'].shift(-1)
    
    # Remove columns that are all NaN or mostly NaN
    nan_threshold = 0.5  # Remove columns with more than 50% NaN values
    nan_ratio = df.isnull().sum() / len(df)
    columns_to_drop = nan_ratio[nan_ratio > nan_threshold].index
    df = df.drop(columns=columns_to_drop)
    
    # Fill NaN values with forward fill, then backward fill
    df = df.ffill().bfill()
    
    # Remove any remaining NaN values
    df = df.dropna()
    
    return df


def test_regime_specific_validation(ticker: str, ensemble: RegimeSpecificEnsemble) -> dict:
    """Test regime-specific validation for a single ticker."""
    logger.info(f"\n{'='*80}")
    logger.info(f"TESTING REGIME-SPECIFIC VALIDATION: {ticker}")
    logger.info(f"{'='*80}")
    
    try:
        # Load and prepare data
        data = load_walk_forward_data(ticker)
        data = create_engineered_features(data)
        
        # Remove rows with NaN values
        data = data.dropna().reset_index(drop=True)
        
        if len(data) < 100:
            logger.warning(f"Insufficient data for {ticker}: {len(data)} samples")
            return None
        
        # Initialize validator
        validator = WalkForwardValidator(
            initial_train_size=50,
            test_size=5,
            step_size=3,
            window_type='expanding'
        )
        
        # Run validation with regime-specific ensemble
        summary = validator.validate_ensemble(
            data=data,
            ticker=ticker,
            ensemble=ensemble,
            save_results=True
        )
        
        # Extract regime-specific performance
        regime_performance = {}
        for regime in ['LOW', 'MEDIUM', 'HIGH']:
            regime_windows = [w for w in summary.window_results 
                            if w.get('volatility_regime') == regime]
            
            if len(regime_windows) > 0:
                regime_performance[regime] = {
                    'windows': len(regime_windows),
                    'mean_mae': np.mean([w['mae'] for w in regime_windows]),
                    'mean_directional_accuracy': np.mean([w['directional_accuracy'] for w in regime_windows]),
                    'std_directional_accuracy': np.std([w['directional_accuracy'] for w in regime_windows])
                }
        
        result = {
            'ticker': ticker,
            'total_windows': summary.total_windows,
            'mean_mae': summary.mean_mae,
            'mean_directional_accuracy': summary.mean_directional_accuracy,
            'low_windows': summary.low_windows,
            'medium_windows': summary.medium_windows,
            'high_windows': summary.high_windows,
            'regime_performance': regime_performance
        }
        
        logger.info(f"✓ {ticker} regime-specific validation completed")
        logger.info(f"  Total Windows: {summary.total_windows}")
        logger.info(f"  Mean Directional Accuracy: {summary.mean_directional_accuracy:.1f}%")
        logger.info(f"  Regime Distribution: {summary.low_windows} low, {summary.medium_windows} medium, {summary.high_windows} high")
        
        return result
        
    except Exception as e:
        logger.error(f"❌ {ticker} regime-specific validation failed: {e}")
        return None


def compare_with_baseline(ticker: str, ensemble: RegimeSpecificEnsemble) -> dict:
    """Compare regime-specific performance with baseline model."""
    logger.info(f"\n{'='*60}")
    logger.info(f"COMPARING WITH BASELINE: {ticker}")
    logger.info(f"{'='*60}")
    
    try:
        # Load data
        data = load_walk_forward_data(ticker)
        data = create_engineered_features(data)
        data = data.dropna().reset_index(drop=True)
        
        if len(data) < 100:
            logger.warning(f"Insufficient data for {ticker}: {len(data)} samples")
            return None
        
        # Test with regime-specific ensemble
        validator = WalkForwardValidator(
            initial_train_size=50,
            test_size=5,
            step_size=3,
            window_type='expanding'
        )
        
        # Regime-specific validation
        regime_summary = validator.validate_ensemble(
            data=data,
            ticker=ticker,
            ensemble=ensemble,
            save_results=False
        )
        
        # Baseline validation (no ensemble)
        baseline_summary = validator.validate_ensemble(
            data=data,
            ticker=ticker,
            ensemble=None,
            save_results=False
        )
        
        # Calculate improvements
        mae_improvement = ((baseline_summary.mean_mae - regime_summary.mean_mae) / baseline_summary.mean_mae) * 100
        directional_improvement = regime_summary.mean_directional_accuracy - baseline_summary.mean_directional_accuracy
        
        comparison = {
            'ticker': ticker,
            'baseline_mae': baseline_summary.mean_mae,
            'regime_mae': regime_summary.mean_mae,
            'mae_improvement_pct': mae_improvement,
            'baseline_directional': baseline_summary.mean_directional_accuracy,
            'regime_directional': regime_summary.mean_directional_accuracy,
            'directional_improvement': directional_improvement
        }
        
        logger.info(f"Baseline MAE: {baseline_summary.mean_mae:.3f}")
        logger.info(f"Regime MAE: {regime_summary.mean_mae:.3f}")
        logger.info(f"MAE Improvement: {mae_improvement:.1f}%")
        logger.info(f"Baseline Directional: {baseline_summary.mean_directional_accuracy:.1f}%")
        logger.info(f"Regime Directional: {regime_summary.mean_directional_accuracy:.1f}%")
        logger.info(f"Directional Improvement: {directional_improvement:.1f}%")
        
        return comparison
        
    except Exception as e:
        logger.error(f"❌ {ticker} comparison failed: {e}")
        return None


def main():
    """Run regime-specific validation tests."""
    logger.info("Starting Regime-Specific Validation Tests")
    logger.info(f"Timestamp: {datetime.now().isoformat()}")
    
    # Load the regime-specific ensemble
    ensemble = RegimeSpecificEnsemble("models/regime_specific")
    
    if not ensemble.load_models():
        logger.error("Failed to load regime-specific models. Please train them first.")
        return False
    
    logger.info("✓ Loaded regime-specific ensemble")
    
    # Test tickers
    test_tickers = ['NASDAQ_CRWD', 'NASDAQ_CLSK', 'NASDAQ_SOFI', 'NYSE_DIS', 'NYSE_TSM', 'NYSE_SMR']
    
    results = []
    comparisons = []
    
    # Test each ticker
    for ticker in test_tickers:
        try:
            # Regime-specific validation
            result = test_regime_specific_validation(ticker, ensemble)
            if result:
                results.append(result)
            
            # Comparison with baseline
            comparison = compare_with_baseline(ticker, ensemble)
            if comparison:
                comparisons.append(comparison)
                
        except Exception as e:
            logger.error(f"Failed to test {ticker}: {e}")
            continue
    
    # Print summary
    if results:
        logger.info(f"\n{'='*80}")
        logger.info("REGIME-SPECIFIC VALIDATION SUMMARY")
        logger.info(f"{'='*80}")
        
        df_results = pd.DataFrame(results)
        
        logger.info(f"\nOverall Performance:")
        logger.info(f"  Total tickers tested: {len(df_results)}")
        logger.info(f"  Average Directional Accuracy: {df_results['mean_directional_accuracy'].mean():.1f}%")
        logger.info(f"  Average MAE: {df_results['mean_mae'].mean():.3f}")
        
        # Regime-specific performance
        logger.info(f"\nRegime-Specific Performance:")
        for regime in ['LOW', 'MEDIUM', 'HIGH']:
            regime_data = []
            for result in results:
                if regime in result['regime_performance']:
                    regime_data.append(result['regime_performance'][regime])
            
            if regime_data:
                avg_acc = np.mean([r['mean_directional_accuracy'] for r in regime_data])
                avg_mae = np.mean([r['mean_mae'] for r in regime_data])
                total_windows = sum([r['windows'] for r in regime_data])
                
                logger.info(f"  {regime} Regime: {avg_acc:.1f}% accuracy, {avg_mae:.3f} MAE, {total_windows} windows")
    
    # Print comparison summary
    if comparisons:
        logger.info(f"\n{'='*80}")
        logger.info("BASELINE COMPARISON SUMMARY")
        logger.info(f"{'='*80}")
        
        df_comparisons = pd.DataFrame(comparisons)
        
        avg_mae_improvement = df_comparisons['mae_improvement_pct'].mean()
        avg_directional_improvement = df_comparisons['directional_improvement'].mean()
        
        logger.info(f"Average MAE Improvement: {avg_mae_improvement:.1f}%")
        logger.info(f"Average Directional Accuracy Improvement: {avg_directional_improvement:.1f}%")
        
        # Best improvements
        best_mae_improvement = df_comparisons.loc[df_comparisons['mae_improvement_pct'].idxmax()]
        best_directional_improvement = df_comparisons.loc[df_comparisons['directional_improvement'].idxmax()]
        
        logger.info(f"Best MAE Improvement: {best_mae_improvement['ticker']} ({best_mae_improvement['mae_improvement_pct']:.1f}%)")
        logger.info(f"Best Directional Improvement: {best_directional_improvement['ticker']} ({best_directional_improvement['directional_improvement']:.1f}%)")
    
    # Save results
    if results:
        results_file = Path('validation_results/regime_specific_test_results.csv')
        results_file.parent.mkdir(exist_ok=True)
        df_results.to_csv(results_file, index=False)
        logger.info(f"✓ Results saved to: {results_file}")
    
    if comparisons:
        comparison_file = Path('validation_results/regime_specific_comparison.csv')
        df_comparisons.to_csv(comparison_file, index=False)
        logger.info(f"✓ Comparison results saved to: {comparison_file}")
    
    logger.info(f"\n{'='*80}")
    logger.info("REGIME-SPECIFIC TESTING COMPLETE")
    logger.info(f"{'='*80}")
    
    return len(results) > 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
