#!/usr/bin/env python3
"""
High Regime Pooling Script
Combines HIGH regime windows from multiple assets to train a unified high volatility model.
"""

import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Tuple
import pandas as pd
import numpy as np
import xgboost as xgb
from sklearn.metrics import accuracy_score, mean_absolute_error

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from main_production_system.core.walk_forward_validation import WalkForwardValidator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('validation_results/high_regime_pooling/high_regime_training.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class HighRegimePooling:
    """Manages pooling of HIGH regime windows for unified model training."""
    
    def __init__(self, tickers: List[str] = None, step_size: int = 3):
        """Initialize high regime pooling."""
        self.tickers = tickers or ['CLSK', 'CRWD', 'TSM', 'SMR']
        self.step_size = step_size
        self.high_regime_data = []
        self.high_regime_windows = []
        
        # Create output directories
        self._create_directories()
        
        logger.info(f"High regime pooling initialized")
        logger.info(f"Tickers: {self.tickers}")
        logger.info(f"Step size: {step_size}")
    
    def _create_directories(self):
        """Create necessary output directories."""
        base_path = Path("validation_results/high_regime_pooling")
        base_path.mkdir(parents=True, exist_ok=True)
        
        (base_path / "models").mkdir(exist_ok=True)
        (base_path / "logs").mkdir(exist_ok=True)
        (base_path / "results").mkdir(exist_ok=True)
        (base_path / "pooled_data").mkdir(exist_ok=True)
    
    def load_ticker_data(self, ticker: str) -> pd.DataFrame:
        """Load data for a specific ticker."""
        # Try walk-forward-csv folder first
        walk_forward_dir = Path('/Users/ericpeterson/ml_analysis_platform/walk-foward-csv')
        
        # Try multiple naming patterns
        data_paths = [
            walk_forward_dir / f'NASDAQ_{ticker}_2019_2021.csv',
            walk_forward_dir / f'NASDAQ_{ticker}, 120_*.csv',
            walk_forward_dir / f'NYSE_{ticker}, 120_*.csv',
            walk_forward_dir / f'NASDAQ_{ticker}, 240_*.csv',
        ]
        
        # Also check for files using glob patterns
        for pattern in [f'*{ticker}*.csv']:
            matching_files = list(walk_forward_dir.glob(pattern))
            if matching_files:
                data_paths.insert(0, matching_files[0])
        
        for data_path in data_paths:
            if data_path.exists():
                logger.info(f"Loading {ticker} data from: {data_path}")
                df = pd.read_csv(data_path)
                
                # Handle timestamp column
                if 'timestamp' in df.columns and df['timestamp'].dtype == 'object':
                    df['timestamp'] = pd.to_datetime(df['timestamp'])
                elif 'time' in df.columns:
                    df['timestamp'] = pd.to_datetime(df['time'], unit='s', utc=True)
                elif 'date' in df.columns:
                    df['timestamp'] = pd.to_datetime(df['date'], utc=True)
                
                # Ensure we have OHLC data
                required_cols = ['open', 'high', 'low', 'close']
                if all(col in df.columns for col in required_cols):
                    df = df.sort_values('timestamp').reset_index(drop=True)
                    logger.info(f"✓ Loaded {len(df)} data points for {ticker}")
                    return df
                else:
                    logger.warning(f"Missing required columns in {data_path}")
                    continue
        
        raise FileNotFoundError(f"No data found for ticker {ticker}")
    
    def identify_high_regime_windows(self, data: pd.DataFrame, ticker: str) -> List[Dict[str, Any]]:
        """Identify HIGH regime windows for a ticker."""
        logger.info(f"Identifying HIGH regime windows for {ticker}...")
        
        # Initialize validator with smaller step size for more windows
        validator = WalkForwardValidator(
            initial_train_size=200,
            test_size=15,
            step_size=self.step_size,
            window_type='expanding'
        )
        
        # Run validation to get regime information
        summary = validator.validate_ensemble(
            data=data,
            ticker=ticker,
            ensemble=None,  # Use fallback forecasts
            save_results=False
        )
        
        # Extract HIGH regime windows
        high_windows = []
        for window_result in summary.window_results:
            if window_result['volatility_regime'] == 'HIGH':
                high_windows.append({
                    'ticker': ticker,
                    'window': window_result['window'],
                    'train_size': window_result['train_size'],
                    'test_start': window_result['test_start'],
                    'test_end': window_result['test_end'],
                    'mae': window_result['mae'],
                    'directional_accuracy': window_result['directional_accuracy'],
                    'volatility_regime': window_result['volatility_regime']
                })
        
        logger.info(f"Found {len(high_windows)} HIGH regime windows for {ticker}")
        return high_windows
    
    def pool_high_regime_data(self) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
        """Pool HIGH regime data from all tickers."""
        logger.info(f"\n{'='*70}")
        logger.info("POOLING HIGH REGIME DATA")
        logger.info(f"{'='*70}")
        
        all_high_windows = []
        pooled_data = []
        
        for ticker in self.tickers:
            try:
                # Load data
                data = self.load_ticker_data(ticker)
                
                # Identify HIGH regime windows
                high_windows = self.identify_high_regime_windows(data, ticker)
                all_high_windows.extend(high_windows)
                
                # Extract HIGH regime data segments
                for window in high_windows:
                    # Calculate data indices for this window
                    train_start = 0
                    train_end = window['train_size']
                    test_start = train_end
                    test_end = test_start + 15  # test_size
                    
                    # Extract window data
                    window_data = data.iloc[test_start:test_end].copy()
                    window_data['ticker'] = ticker
                    window_data['window_id'] = f"{ticker}_{window['window']}"
                    window_data['regime'] = 'HIGH'
                    
                    pooled_data.append(window_data)
                
            except Exception as e:
                logger.warning(f"Failed to process {ticker}: {e}")
                continue
        
        # Combine all HIGH regime data
        if pooled_data:
            pooled_df = pd.concat(pooled_data, ignore_index=True)
            logger.info(f"✓ Pooled {len(pooled_df)} HIGH regime data points")
            logger.info(f"✓ Total HIGH regime windows: {len(all_high_windows)}")
        else:
            logger.warning("No HIGH regime data found!")
            pooled_df = pd.DataFrame()
        
        return pooled_df, all_high_windows
    
    def create_high_regime_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """Create features optimized for high volatility prediction."""
        df = data.copy()
        
        # Volatility features (key for HIGH regime)
        df['returns'] = df['close'].pct_change()
        df['volatility_5'] = df['returns'].rolling(5).std()
        df['volatility_10'] = df['returns'].rolling(10).std()
        df['volatility_20'] = df['returns'].rolling(20).std()
        
        # Price momentum in high volatility
        df['momentum_3'] = df['close'] / df['close'].shift(3) - 1
        df['momentum_5'] = df['close'] / df['close'].shift(5) - 1
        df['momentum_10'] = df['close'] / df['close'].shift(10) - 1
        
        # Volatility regime indicators
        df['high_vol_indicator'] = (df['volatility_10'] > df['volatility_10'].quantile(0.8)).astype(int)
        df['extreme_vol_indicator'] = (df['volatility_5'] > df['volatility_5'].quantile(0.9)).astype(int)
        
        # Price position relative to recent range
        df['price_position_10'] = (df['close'] - df['close'].rolling(10).min()) / (df['close'].rolling(10).max() - df['close'].rolling(10).min())
        df['price_position_20'] = (df['close'] - df['close'].rolling(20).min()) / (df['close'].rolling(20).max() - df['close'].rolling(20).min())
        
        # Volume features (if available)
        if 'volume' in df.columns:
            df['volume_volatility'] = df['volume'].rolling(10).std()
            df['volume_momentum'] = df['volume'] / df['volume'].rolling(5).mean() - 1
        else:
            df['volume_volatility'] = 0
            df['volume_momentum'] = 0
        
        # Cross-asset features (if multiple tickers)
        if 'ticker' in df.columns:
            df['ticker_encoded'] = pd.Categorical(df['ticker']).codes
        
        # Lagged features for high volatility prediction
        for lag in [1, 2, 3, 5]:
            df[f'returns_lag_{lag}'] = df['returns'].shift(lag)
            df[f'volatility_lag_{lag}'] = df['volatility_5'].shift(lag)
        
        # Target: Direction of next price movement
        df['next_return'] = df['returns'].shift(-1)
        df['direction_target'] = (df['next_return'] > 0).astype(int)
        
        # Drop rows with NaN values
        df = df.dropna()
        
        return df
    
    def train_high_regime_model(self, pooled_data: pd.DataFrame) -> Tuple[xgb.XGBRegressor, Dict[str, Any]]:
        """Train XGBoost model on pooled HIGH regime data."""
        logger.info("Training unified HIGH regime model...")
        
        # Create features
        df = self.create_high_regime_features(pooled_data)
        
        # Prepare features and target
        feature_cols = [col for col in df.columns if col not in [
            'timestamp', 'open', 'high', 'low', 'close', 'volume', 'next_return', 
            'direction_target', 'ticker', 'window_id', 'regime'
        ]]
        
        X = df[feature_cols].values
        y = df['next_return'].values
        
        logger.info(f"Training data shape: {X.shape}")
        logger.info(f"Features: {len(feature_cols)}")
        
        # Split data for validation
        split_idx = int(len(X) * 0.8)
        X_train, X_val = X[:split_idx], X[split_idx:]
        y_train, y_val = y[:split_idx], y[split_idx:]
        
        # XGBoost parameters optimized for high volatility
        xgb_params = {
            'objective': 'reg:squarederror',
            'max_depth': 8,  # Deeper for complex high volatility patterns
            'learning_rate': 0.05,  # Lower learning rate for stability
            'n_estimators': 300,  # More trees for complex patterns
            'subsample': 0.7,  # Lower subsample for regularization
            'colsample_bytree': 0.7,
            'reg_alpha': 0.1,  # L1 regularization
            'reg_lambda': 0.1,  # L2 regularization
            'random_state': 42,
            'n_jobs': -1
        }
        
        logger.info("Training XGBoost model on HIGH regime data...")
        
        # Train model
        model = xgb.XGBRegressor(**xgb_params)
        model.fit(X_train, y_train)
        
        # Evaluate on validation set
        y_pred = model.predict(X_val)
        
        # Calculate metrics
        mae = mean_absolute_error(y_val, y_pred)
        
        # Directional accuracy
        y_val_direction = (y_val > 0).astype(int)
        y_pred_direction = (y_pred > 0).astype(int)
        directional_accuracy = accuracy_score(y_val_direction, y_pred_direction)
        
        metrics = {
            'mae': mae,
            'directional_accuracy': directional_accuracy,
            'n_features': len(feature_cols),
            'n_train_samples': len(X_train),
            'n_val_samples': len(X_val),
            'feature_importance': dict(zip(feature_cols, model.feature_importances_))
        }
        
        logger.info(f"Validation MAE: {mae:.4f}")
        logger.info(f"Validation Directional Accuracy: {directional_accuracy:.4f}")
        
        return model, metrics
    
    def test_high_regime_model(self, model: xgb.XGBRegressor, pooled_data: pd.DataFrame) -> Dict[str, Any]:
        """Test the trained model on HIGH regime data."""
        logger.info("Testing HIGH regime model...")
        
        # Create features
        df = self.create_high_regime_features(pooled_data)
        
        # Prepare features and target
        feature_cols = [col for col in df.columns if col not in [
            'timestamp', 'open', 'high', 'low', 'close', 'volume', 'next_return', 
            'direction_target', 'ticker', 'window_id', 'regime'
        ]]
        
        X = df[feature_cols].values
        y = df['next_return'].values
        
        # Make predictions
        y_pred = model.predict(X)
        
        # Calculate metrics
        mae = mean_absolute_error(y, y_pred)
        
        # Directional accuracy
        y_direction = (y > 0).astype(int)
        y_pred_direction = (y_pred > 0).astype(int)
        directional_accuracy = accuracy_score(y_direction, y_pred_direction)
        
        # Per-ticker performance
        ticker_performance = {}
        for ticker in df['ticker'].unique():
            ticker_mask = df['ticker'] == ticker
            ticker_y = y[ticker_mask]
            ticker_pred = y_pred[ticker_mask]
            
            ticker_mae = mean_absolute_error(ticker_y, ticker_pred)
            ticker_direction = accuracy_score(
                (ticker_y > 0).astype(int),
                (ticker_pred > 0).astype(int)
            )
            
            ticker_performance[ticker] = {
                'mae': ticker_mae,
                'directional_accuracy': ticker_direction,
                'n_samples': ticker_mask.sum()
            }
        
        return {
            'overall_mae': mae,
            'overall_directional_accuracy': directional_accuracy,
            'ticker_performance': ticker_performance,
            'n_total_samples': len(y)
        }
    
    def save_model_and_results(self, model: xgb.XGBRegressor, metrics: Dict[str, Any], 
                              test_results: Dict[str, Any], high_windows: List[Dict[str, Any]]):
        """Save trained model and results."""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Save model
        model_path = Path(f"validation_results/high_regime_pooling/models/high_regime_unified_{timestamp}.pkl")
        import pickle
        with open(model_path, 'wb') as f:
            pickle.dump(model, f)
        
        # Save pooled data
        pooled_data_path = Path(f"validation_results/high_regime_pooling/pooled_data/high_regime_data_{timestamp}.csv")
        # Note: This would save the pooled data if needed
        
        # Save results
        results = {
            'tickers': self.tickers,
            'step_size': self.step_size,
            'n_high_windows': len(high_windows),
            'training_metrics': metrics,
            'test_results': test_results,
            'high_windows': high_windows,
            'timestamp': datetime.now().isoformat()
        }
        
        results_path = Path(f"validation_results/high_regime_pooling/results/high_regime_results_{timestamp}.json")
        with open(results_path, 'w') as f:
            json.dump(results, f, indent=2)
        
        logger.info(f"✓ Model saved: {model_path}")
        logger.info(f"✓ Results saved: {results_path}")
        
        return model_path, results_path
    
    def run_full_pooling(self) -> Dict[str, Any]:
        """Run complete high regime pooling pipeline."""
        logger.info(f"\n{'='*70}")
        logger.info("HIGH REGIME POOLING")
        logger.info(f"{'='*70}")
        
        try:
            # Pool HIGH regime data
            pooled_data, high_windows = self.pool_high_regime_data()
            
            if pooled_data.empty:
                raise ValueError("No HIGH regime data found to pool!")
            
            # Train unified model
            model, metrics = self.train_high_regime_model(pooled_data)
            
            # Test model
            test_results = self.test_high_regime_model(model, pooled_data)
            
            # Save model and results
            model_path, results_path = self.save_model_and_results(model, metrics, test_results, high_windows)
            
            # Log final results
            logger.info(f"\n{'='*70}")
            logger.info("HIGH REGIME POOLING RESULTS")
            logger.info(f"{'='*70}")
            logger.info(f"Tickers pooled: {self.tickers}")
            logger.info(f"Total HIGH regime windows: {len(high_windows)}")
            logger.info(f"Total data points: {test_results['n_total_samples']}")
            logger.info(f"Overall MAE: {test_results['overall_mae']:.4f}")
            logger.info(f"Overall Directional Accuracy: {test_results['overall_directional_accuracy']:.4f}")
            logger.info(f"Model saved: {model_path}")
            logger.info(f"Results saved: {results_path}")
            
            # Per-ticker breakdown
            logger.info("\nPer-ticker performance:")
            for ticker, perf in test_results['ticker_performance'].items():
                logger.info(f"  {ticker}: MAE {perf['mae']:.4f}, Dir {perf['directional_accuracy']:.4f} ({perf['n_samples']} samples)")
            
            return {
                'model_path': str(model_path),
                'results_path': str(results_path),
                'metrics': metrics,
                'test_results': test_results,
                'high_windows': high_windows
            }
            
        except Exception as e:
            logger.error(f"High regime pooling failed: {e}")
            raise

def main():
    """Main execution function."""
    try:
        # Initialize high regime pooling
        pooling = HighRegimePooling(
            tickers=['CLSK', 'CRWD', 'TSM', 'SMR'],
            step_size=3
        )
        
        # Run pooling
        results = pooling.run_full_pooling()
        
        logger.info(f"\n🎯 High regime pooling completed!")
        logger.info(f"Expected: 44.6% → 58-65% HIGH regime accuracy")
        
    except Exception as e:
        logger.error(f"High regime pooling failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
