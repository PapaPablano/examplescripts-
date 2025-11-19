#!/usr/bin/env python3
"""
Comprehensive Walk-Forward Validation Test Suite

Tests the walk-forward validation system across a diverse set of stocks:
- STABLE: DIS, TSM, CRWD (low volatility, established companies)
- VOLATILE: CLSK, SMR, SOFI (high volatility, growth/penny stocks)
- MIXED: Different timeframes (120min, 240min) and market caps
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


def categorize_stocks():
    """Categorize stocks by volatility and characteristics."""
    return {
        'STABLE': {
            'NYSE_DIS': 'Disney - Entertainment, Low Volatility',
            'NYSE_TSM': 'Taiwan Semiconductor - Tech, Medium Volatility', 
            'NASDAQ_CRWD': 'CrowdStrike - Cybersecurity, Low Volatility'
        },
        'VOLATILE': {
            'NASDAQ_CLSK': 'CleanSpark - Bitcoin Mining, Extreme Volatility',
            'NYSE_SMR': 'NuScale Power - Nuclear, High Volatility',
            'NASDAQ_SOFI': 'SoFi - Fintech, High Volatility'
        }
    }


def test_enhanced_regime_detection():
    """Test the enhanced 3-tier regime detection system."""
    logger.info(f"\n{'='*80}")
    logger.info("ENHANCED REGIME DETECTION TEST")
    logger.info(f"{'='*80}")
    
    categories = categorize_stocks()
    regime_results = []
    
    for category, stocks in categories.items():
        for ticker in stocks.keys():
            try:
                data = load_walk_forward_data(ticker)
                
                # Test with smaller windows for regime detection
                validator = WalkForwardValidator(
                    initial_train_size=50,
                    test_size=5,
                    step_size=3,
                    window_type='expanding'
                )
                
                summary = validator.validate_ensemble(
                    data=data,
                    ticker=ticker,
                    ensemble=None,
                    save_results=False  # Don't save for this test
                )
                
                regime_results.append({
                    'ticker': ticker,
                    'category': category,
                    'low_windows': summary.low_windows,
                    'medium_windows': summary.medium_windows,
                    'high_windows': summary.high_windows,
                    'total_windows': summary.total_windows,
                    'low_percentage': (summary.low_windows / summary.total_windows) * 100,
                    'medium_percentage': (summary.medium_windows / summary.total_windows) * 100,
                    'high_percentage': (summary.high_windows / summary.total_windows) * 100,
                    'mae_as_pct_of_price': summary.mae_as_pct_of_price
                })
                
                logger.info(f"✓ {ticker}: {summary.low_windows} low, {summary.medium_windows} medium, {summary.high_windows} high")
                
            except Exception as e:
                logger.error(f"❌ {ticker} enhanced regime test failed: {e}")
                continue
    
    # Analyze enhanced regime detection
    if regime_results:
        df_regimes = pd.DataFrame(regime_results)
        
        logger.info(f"\nEnhanced Regime Analysis:")
        logger.info(f"{'Ticker':<12} {'Category':<10} {'Low':<6} {'Med':<6} {'High':<6} {'Low%':<6} {'Med%':<6} {'High%':<6} {'MAE%':<8}")
        logger.info("-" * 80)
        
        for _, row in df_regimes.iterrows():
            logger.info(f"{row['ticker']:<12} {row['category']:<10} {row['low_windows']:<6} {row['medium_windows']:<6} {row['high_windows']:<6} {row['low_percentage']:<6.1f} {row['medium_percentage']:<6.1f} {row['high_percentage']:<6.1f} {row['mae_as_pct_of_price']:<8.2f}")
        
        # Check if enhanced regime detection provides better differentiation
        volatile_stocks = df_regimes[df_regimes['category'] == 'VOLATILE']
        stable_stocks = df_regimes[df_regimes['category'] == 'STABLE']
        
        if len(volatile_stocks) > 0 and len(stable_stocks) > 0:
            avg_volatile_high = volatile_stocks['high_percentage'].mean()
            avg_stable_high = stable_stocks['high_percentage'].mean()
            avg_volatile_medium = volatile_stocks['medium_percentage'].mean()
            avg_stable_medium = stable_stocks['medium_percentage'].mean()
            
            logger.info(f"\nEnhanced Regime Detection Summary:")
            logger.info(f"  Volatile stocks avg high volatility: {avg_volatile_high:.1f}%")
            logger.info(f"  Stable stocks avg high volatility: {avg_stable_high:.1f}%")
            logger.info(f"  Volatile stocks avg medium volatility: {avg_volatile_medium:.1f}%")
            logger.info(f"  Stable stocks avg medium volatility: {avg_stable_medium:.1f}%")
            
            if avg_volatile_high > avg_stable_high:
                logger.info("✓ Enhanced volatility regime detection working correctly")
            else:
                logger.warning("⚠️ Enhanced volatility regime detection may need further adjustment")
    
    return regime_results


def test_stock_category(category: str, stocks: dict, test_params: dict):
    """Test walk-forward validation for a category of stocks."""
    logger.info(f"\n{'='*80}")
    logger.info(f"TESTING {category} STOCKS")
    logger.info(f"{'='*80}")
    
    results = []
    
    for ticker, description in stocks.items():
        logger.info(f"\n{'-'*60}")
        logger.info(f"Testing: {ticker} - {description}")
        logger.info(f"{'-'*60}")
        
        try:
            # Load data
            data = load_walk_forward_data(ticker)
            
            # Initialize validator with category-specific parameters
            validator = WalkForwardValidator(
                initial_train_size=test_params['initial_train_size'],
                test_size=test_params['test_size'],
                step_size=test_params['step_size'],
                window_type='expanding'
            )
            
            # Run validation
            summary = validator.validate_ensemble(
                data=data,
                ticker=ticker,
                ensemble=None,  # Use fallback forecasts
                save_results=True
            )
            
            # Store results
            results.append({
                'ticker': ticker,
                'description': description,
                'category': category,
                'data_points': len(data),
                'total_windows': summary.total_windows,
                'mean_mae': summary.mean_mae,
                'std_mae': summary.std_mae,
                'mean_rmse': summary.mean_rmse,
                'mean_directional_accuracy': summary.mean_directional_accuracy,
                'stable_windows': summary.stable_windows,
                'volatile_windows': summary.volatile_windows,
                'best_window_mae': summary.best_window['mae'],
                'worst_window_mae': summary.worst_window['mae']
            })
            
            logger.info(f"✓ {ticker} validation completed successfully")
            
        except Exception as e:
            logger.error(f"❌ {ticker} validation failed: {e}")
            continue
    
    return results


def test_cross_category_comparison():
    """Test validation across all stock categories."""
    logger.info(f"\n{'='*80}")
    logger.info("CROSS-CATEGORY COMPARISON TEST")
    logger.info(f"{'='*80}")
    
    categories = categorize_stocks()
    all_tickers = []
    data_sources = {}
    
    # Load all data
    for category, stocks in categories.items():
        for ticker in stocks.keys():
            try:
                data_sources[ticker] = load_walk_forward_data(ticker)
                all_tickers.append(ticker)
            except Exception as e:
                logger.warning(f"Could not load {ticker}: {e}")
    
    if not all_tickers:
        logger.error("No data loaded for cross-category test")
        return None
    
    # Initialize validator
    validator = WalkForwardValidator(
        initial_train_size=100,  # Smaller for faster testing
        test_size=10,
        step_size=8,
        window_type='expanding'
    )
    
    try:
        # Run backtest across all tickers
        comparison = validator.backtest_across_regimes(all_tickers, data_sources)
        
        logger.info(f"✓ Cross-category validation completed")
        logger.info(f"  Tickers tested: {len(comparison)}")
        logger.info(f"  Results:\n{comparison[['ticker', 'mean_mae', 'mean_directional_accuracy']].to_string(index=False)}")
        
        return comparison
        
    except Exception as e:
        logger.error(f"❌ Cross-category test failed: {e}")
        return None


def test_volatility_regime_detection():
    """Test volatility regime detection across different stock types."""
    logger.info(f"\n{'='*80}")
    logger.info("VOLATILITY REGIME DETECTION TEST")
    logger.info(f"{'='*80}")
    
    categories = categorize_stocks()
    regime_results = []
    
    for category, stocks in categories.items():
        for ticker in stocks.keys():
            try:
                data = load_walk_forward_data(ticker)
                
                # Test with smaller windows for regime detection
                validator = WalkForwardValidator(
                    initial_train_size=50,
                    test_size=5,
                    step_size=3,
                    window_type='expanding'
                )
                
                summary = validator.validate_ensemble(
                    data=data,
                    ticker=ticker,
                    ensemble=None,
                    save_results=False  # Don't save for this test
                )
                
                regime_results.append({
                    'ticker': ticker,
                    'category': category,
                    'stable_windows': summary.stable_windows,
                    'volatile_windows': summary.volatile_windows,
                    'total_windows': summary.total_windows,
                    'volatile_percentage': (summary.volatile_windows / summary.total_windows) * 100
                })
                
                logger.info(f"✓ {ticker}: {summary.stable_windows} stable, {summary.volatile_windows} volatile windows")
                
            except Exception as e:
                logger.error(f"❌ {ticker} regime test failed: {e}")
                continue
    
    # Analyze regime detection
    if regime_results:
        df_regimes = pd.DataFrame(regime_results)
        
        logger.info(f"\nVolatility Regime Analysis:")
        logger.info(f"{'Ticker':<12} {'Category':<10} {'Stable':<8} {'Volatile':<9} {'Vol%':<6}")
        logger.info("-" * 60)
        
        for _, row in df_regimes.iterrows():
            logger.info(f"{row['ticker']:<12} {row['category']:<10} {row['stable_windows']:<8} {row['volatile_windows']:<9} {row['volatile_percentage']:<6.1f}%")
        
        # Check if volatile stocks are correctly identified
        volatile_stocks = df_regimes[df_regimes['category'] == 'VOLATILE']
        stable_stocks = df_regimes[df_regimes['category'] == 'STABLE']
        
        if len(volatile_stocks) > 0 and len(stable_stocks) > 0:
            avg_volatile_pct = volatile_stocks['volatile_percentage'].mean()
            avg_stable_pct = stable_stocks['volatile_percentage'].mean()
            
            logger.info(f"\nRegime Detection Summary:")
            logger.info(f"  Volatile stocks avg volatile windows: {avg_volatile_pct:.1f}%")
            logger.info(f"  Stable stocks avg volatile windows: {avg_stable_pct:.1f}%")
            
            if avg_volatile_pct > avg_stable_pct:
                logger.info("✓ Volatility regime detection working correctly")
            else:
                logger.warning("⚠️ Volatility regime detection may need adjustment")
    
    return regime_results


def main():
    """Run comprehensive walk-forward validation tests."""
    logger.info("Starting Comprehensive Walk-Forward Validation Tests")
    logger.info(f"Timestamp: {datetime.now().isoformat()}")
    logger.info(f"Test Data Directory: walk-foward-csv/")
    
    # Test parameters
    test_params = {
        'initial_train_size': 80,
        'test_size': 10,
        'step_size': 6,
        'window_type': 'expanding'
    }
    
    categories = categorize_stocks()
    all_results = []
    
    # Test each category
    for category, stocks in categories.items():
        results = test_stock_category(category, stocks, test_params)
        all_results.extend(results)
    
    # Cross-category comparison
    cross_category_results = test_cross_category_comparison()
    
    # Volatility regime detection test
    regime_results = test_volatility_regime_detection()
    
    # Enhanced regime detection test
    enhanced_regime_results = test_enhanced_regime_detection()
    
    # Final summary
    logger.info(f"\n{'='*80}")
    logger.info("COMPREHENSIVE TEST SUMMARY")
    logger.info(f"{'='*80}")
    
    if all_results:
        df_results = pd.DataFrame(all_results)
        
        # Summary by category
        category_summary = df_results.groupby('category').agg({
            'total_windows': 'sum',
            'mean_mae': 'mean',
            'mean_directional_accuracy': 'mean',
            'ticker': 'count'
        }).round(2)
        
        logger.info(f"\nResults by Category:")
        logger.info(category_summary.to_string())
        
        # Overall performance
        logger.info(f"\nOverall Performance:")
        logger.info(f"  Total stocks tested: {len(df_results)}")
        logger.info(f"  Total validation windows: {df_results['total_windows'].sum()}")
        logger.info(f"  Average MAE: {df_results['mean_mae'].mean():.2f}")
        logger.info(f"  Average Directional Accuracy: {df_results['mean_directional_accuracy'].mean():.1f}%")
        
        # Best and worst performers
        best_mae = df_results.loc[df_results['mean_mae'].idxmin()]
        worst_mae = df_results.loc[df_results['mean_mae'].idxmax()]
        best_directional = df_results.loc[df_results['mean_directional_accuracy'].idxmax()]
        
        logger.info(f"\nBest Performers:")
        logger.info(f"  Lowest MAE: {best_mae['ticker']} ({best_mae['mean_mae']:.2f})")
        logger.info(f"  Best Directional: {best_directional['ticker']} ({best_directional['mean_directional_accuracy']:.1f}%)")
        logger.info(f"  Worst MAE: {worst_mae['ticker']} ({worst_mae['mean_mae']:.2f})")
    
    logger.info(f"\n{'='*80}")
    logger.info("COMPREHENSIVE TESTING COMPLETE")
    logger.info(f"{'='*80}")
    
    # Save results
    if all_results:
        results_file = Path('validation_results/comprehensive_test_results.csv')
        results_file.parent.mkdir(exist_ok=True)
        df_results.to_csv(results_file, index=False)
        logger.info(f"✓ Results saved to: {results_file}")
    
    return len(all_results) > 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
