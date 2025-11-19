#!/usr/bin/env python3
"""
Comprehensive Model Testing Script

This script tests all model variants:
1. Baseline XGBoost (no directional loss)
2. Directional XGBoost (with directional loss)
3. Regime-Specific Ensemble
4. Advanced Directional XGBoost (with advanced features)

And compares their performance across different tickers and regimes.
"""

import sys
import logging
from pathlib import Path
import pandas as pd
import numpy as np
from datetime import datetime
import joblib

# Add the main production system to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'main_production_system'))

from core.walk_forward_validation import WalkForwardValidator
from core.regime_specific_ensemble import RegimeSpecificEnsemble
from core.advanced_directional_features import AdvancedDirectionalFeatures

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
        df['volume'] = 1000000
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
    nan_threshold = 0.5
    nan_ratio = df.isnull().sum() / len(df)
    columns_to_drop = nan_ratio[nan_ratio > nan_threshold].index
    df = df.drop(columns=columns_to_drop)
    
    # Fill NaN values
    df = df.ffill().bfill()
    df = df.dropna()
    
    return df


def create_advanced_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create advanced directional features."""
    # Create basic features first
    df = create_engineered_features(df)
    
    # Add advanced directional features
    advanced_engine = AdvancedDirectionalFeatures()
    advanced_features = advanced_engine.create_advanced_directional_features(df)
    
    # Combine features
    feature_cols = [col for col in df.columns if col not in ['timestamp', 'target', 'time', 'volatility_regime']]
    combined_features = pd.concat([df[feature_cols], advanced_features], axis=1)
    
    # Convert object columns to numeric or drop them
    for col in combined_features.columns:
        if combined_features[col].dtype == 'object':
            try:
                combined_features[col] = pd.to_numeric(combined_features[col], errors='coerce')
            except:
                combined_features = combined_features.drop(columns=[col])
    
    # Fill NaN values
    combined_features = combined_features.ffill().bfill()
    combined_features = combined_features.dropna()
    
    # Ensure all columns are numeric
    combined_features = combined_features.select_dtypes(include=[np.number])
    
    # Add target back
    combined_features['target'] = df['target'].loc[combined_features.index]
    
    return combined_features


def test_model_variant(ticker: str, model_name: str, model, data: pd.DataFrame) -> dict:
    """Test a specific model variant."""
    logger.info(f"\n{'='*80}")
    logger.info(f"TESTING {model_name.upper()}: {ticker}")
    logger.info(f"{'='*80}")
    
    try:
        # Initialize validator
        validator = WalkForwardValidator(
            initial_train_size=50,
            test_size=5,
            step_size=3,
            window_type='expanding'
        )
        
        # Run validation
        if model_name == "regime_specific":
            summary = validator.validate_ensemble(
                data=data,
                ticker=ticker,
                ensemble=model,
                save_results=False
            )
        else:
            summary = validator.validate_ensemble(
                data=data,
                ticker=ticker,
                ensemble=model,
                save_results=False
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
            'model_name': model_name,
            'total_windows': summary.total_windows,
            'mean_mae': summary.mean_mae,
            'mean_directional_accuracy': summary.mean_directional_accuracy,
            'low_windows': summary.low_windows,
            'medium_windows': summary.medium_windows,
            'high_windows': summary.high_windows,
            'regime_performance': regime_performance
        }
        
        logger.info(f"✓ {model_name} validation completed for {ticker}")
        logger.info(f"  Total Windows: {summary.total_windows}")
        logger.info(f"  Mean Directional Accuracy: {summary.mean_directional_accuracy:.1f}%")
        logger.info(f"  Regime Distribution: {summary.low_windows} low, {summary.medium_windows} medium, {summary.high_windows} high")
        
        return result
        
    except Exception as e:
        logger.error(f"❌ {model_name} validation failed for {ticker}: {e}")
        return None


def main():
    """Run comprehensive model testing."""
    logger.info("Starting Comprehensive Model Testing")
    logger.info(f"Timestamp: {datetime.now().isoformat()}")
    
    # Load models
    models = {}
    
    # 1. Baseline XGBoost (no directional loss)
    try:
        baseline_model = joblib.load('xgboost_directional_model.pkl')
        models['baseline'] = baseline_model
        logger.info("✓ Loaded baseline XGBoost model")
    except Exception as e:
        logger.warning(f"Could not load baseline model: {e}")
    
    # 2. Directional XGBoost
    try:
        directional_model = joblib.load('xgboost_directional_model.pkl')
        models['directional'] = directional_model
        logger.info("✓ Loaded directional XGBoost model")
    except Exception as e:
        logger.warning(f"Could not load directional model: {e}")
    
    # 3. Regime-Specific Ensemble
    try:
        regime_ensemble = RegimeSpecificEnsemble("models/regime_specific")
        if regime_ensemble.load_models():
            models['regime_specific'] = regime_ensemble
            logger.info("✓ Loaded regime-specific ensemble")
        else:
            logger.warning("Could not load regime-specific ensemble")
    except Exception as e:
        logger.warning(f"Could not load regime-specific ensemble: {e}")
    
    # 4. Advanced Directional XGBoost
    try:
        advanced_model = joblib.load('xgboost_advanced_directional_model.pkl')
        models['advanced'] = advanced_model
        logger.info("✓ Loaded advanced directional XGBoost model")
    except Exception as e:
        logger.warning(f"Could not load advanced model: {e}")
    
    if not models:
        logger.error("No models loaded. Exiting.")
        return False
    
    # Test tickers
    test_tickers = ['NASDAQ_CRWD', 'NASDAQ_CLSK', 'NASDAQ_SOFI', 'NYSE_DIS', 'NYSE_TSM', 'NYSE_SMR']
    
    all_results = []
    
    # Test each ticker with each model
    for ticker in test_tickers:
        try:
            # Load and prepare data
            data = load_walk_forward_data(ticker)
            data = create_engineered_features(data)
            
            if len(data) < 100:
                logger.warning(f"Insufficient data for {ticker}: {len(data)} samples")
                continue
            
            # Test each model variant
            for model_name, model in models.items():
                if model_name == 'advanced':
                    # Use advanced features for advanced model
                    advanced_data = create_advanced_features(load_walk_forward_data(ticker))
                    if len(advanced_data) < 100:
                        continue
                    result = test_model_variant(ticker, model_name, model, advanced_data)
                else:
                    result = test_model_variant(ticker, model_name, model, data)
                
                if result:
                    all_results.append(result)
                    
        except Exception as e:
            logger.error(f"Failed to test {ticker}: {e}")
            continue
    
    # Analyze results
    if all_results:
        logger.info(f"\n{'='*80}")
        logger.info("COMPREHENSIVE MODEL COMPARISON RESULTS")
        logger.info(f"{'='*80}")
        
        df_results = pd.DataFrame(all_results)
        
        # Overall performance by model
        logger.info(f"\nOverall Performance by Model:")
        model_summary = df_results.groupby('model_name').agg({
            'mean_directional_accuracy': ['mean', 'std', 'count'],
            'mean_mae': ['mean', 'std']
        }).round(2)
        
        logger.info(model_summary)
        
        # Best performing model per ticker
        logger.info(f"\nBest Model per Ticker:")
        best_per_ticker = df_results.loc[df_results.groupby('ticker')['mean_directional_accuracy'].idxmax()]
        for _, row in best_per_ticker.iterrows():
            logger.info(f"  {row['ticker']}: {row['model_name']} ({row['mean_directional_accuracy']:.1f}%)")
        
        # Regime-specific performance
        logger.info(f"\nRegime-Specific Performance:")
        for model_name in df_results['model_name'].unique():
            model_data = df_results[df_results['model_name'] == model_name]
            logger.info(f"\n{model_name.upper()}:")
            
            for regime in ['LOW', 'MEDIUM', 'HIGH']:
                regime_data = []
                for _, row in model_data.iterrows():
                    if regime in row['regime_performance']:
                        regime_data.append(row['regime_performance'][regime])
                
                if regime_data:
                    avg_acc = np.mean([r['mean_directional_accuracy'] for r in regime_data])
                    avg_mae = np.mean([r['mean_mae'] for r in regime_data])
                    total_windows = sum([r['windows'] for r in regime_data])
                    
                    logger.info(f"  {regime} Regime: {avg_acc:.1f}% accuracy, {avg_mae:.3f} MAE, {total_windows} windows")
        
        # Save results
        results_file = Path('validation_results/comprehensive_model_comparison.csv')
        results_file.parent.mkdir(exist_ok=True)
        df_results.to_csv(results_file, index=False)
        logger.info(f"✓ Results saved to: {results_file}")
        
        # Create summary report
        summary_file = Path('validation_results/model_comparison_summary.txt')
        with open(summary_file, 'w') as f:
            f.write("COMPREHENSIVE MODEL COMPARISON SUMMARY\n")
            f.write("="*50 + "\n\n")
            f.write(f"Test Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Total Tickers Tested: {len(test_tickers)}\n")
            f.write(f"Total Results: {len(all_results)}\n\n")
            
            f.write("OVERALL PERFORMANCE BY MODEL:\n")
            f.write("-" * 30 + "\n")
            for model_name in df_results['model_name'].unique():
                model_data = df_results[df_results['model_name'] == model_name]
                avg_acc = model_data['mean_directional_accuracy'].mean()
                avg_mae = model_data['mean_mae'].mean()
                f.write(f"{model_name}: {avg_acc:.1f}% accuracy, {avg_mae:.3f} MAE\n")
            
            f.write(f"\nBEST MODEL PER TICKER:\n")
            f.write("-" * 20 + "\n")
            for _, row in best_per_ticker.iterrows():
                f.write(f"{row['ticker']}: {row['model_name']} ({row['mean_directional_accuracy']:.1f}%)\n")
        
        logger.info(f"✓ Summary report saved to: {summary_file}")
    
    logger.info(f"\n{'='*80}")
    logger.info("COMPREHENSIVE MODEL TESTING COMPLETE")
    logger.info(f"{'='*80}")
    
    return len(all_results) > 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
