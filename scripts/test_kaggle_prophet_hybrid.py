#!/usr/bin/env python3
"""
Test Script for Kaggle-Prophet Hybrid Model
Full 7-Part Kaggle Roadmap Testing & Validation
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
import logging

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root / "main_production_system"))

from core.kaggle_hybrid_with_prophet import KaggleProphetHybrid
from core.kaggle_hybrid_benchmark import benchmark_model, tune_prophet_weight, format_benchmark_report

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def create_sample_data(n_samples: int = 500, n_features: int = 44) -> Tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    """Create sample data for testing."""
    dates = pd.date_range(start='2020-01-01', periods=n_samples, freq='D')
    
    # Create OHLCV data
    np.random.seed(42)
    base_price = 100.0
    prices = []
    current_price = base_price
    
    for i in range(n_samples):
        change = np.random.normal(0, 2)
        current_price = max(10, current_price + change)
        prices.append(current_price)
    
    df_ohlcv = pd.DataFrame({
        'timestamp': dates,
        'open': prices,
        'high': [p * 1.02 for p in prices],
        'low': [p * 0.98 for p in prices],
        'close': prices,
        'volume': np.random.randint(1000000, 5000000, n_samples)
    })
    
    # Create features (technical indicators)
    features = pd.DataFrame()
    features['close'] = prices
    features['volume'] = df_ohlcv['volume'].values
    
    # RSI
    delta = features['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    features['rsi'] = 100 - (100 / (1 + rs))
    
    # MACD
    exp1 = features['close'].ewm(span=12, adjust=False).mean()
    exp2 = features['close'].ewm(span=26, adjust=False).mean()
    features['macd'] = exp1 - exp2
    
    # Moving averages
    for window in [5, 10, 20]:
        features[f'ma_{window}'] = features['close'].rolling(window).mean()
        features[f'std_{window}'] = features['close'].rolling(window).std()
    
    # Lag features
    for lag in [1, 2, 5, 10]:
        features[f'lag_{lag}'] = features['close'].shift(lag)
    
    # Returns
    for period in [1, 5, 10]:
        features[f'return_{period}'] = features['close'].pct_change(period)
    
    # Fill remaining features with random data to reach n_features
    current_features = len(features.columns)
    for i in range(current_features, n_features):
        features[f'feature_{i}'] = np.random.randn(n_samples)
    
    # Create target (next period close)
    y = features['close'].shift(-1).dropna()
    features = features.iloc[:-1]
    df_ohlcv = df_ohlcv.iloc[:-1]
    
    # Fill NaN values
    features = features.fillna(method='bfill').fillna(0)
    
    logger.info(f"Created sample data: {len(features)} samples, {len(features.columns)} features")
    return features, df_ohlcv, y


def create_custom_holidays() -> pd.DataFrame:
    """Create sample custom holidays (earnings, Fed days)."""
    holidays = pd.DataFrame({
        'holiday': ['Earnings_Q1', 'Earnings_Q2', 'Fed_Meeting', 'Earnings_Q3', 'Earnings_Q4'],
        'ds': pd.to_datetime(['2020-03-15', '2020-06-15', '2020-09-20', '2020-12-15', '2021-03-15'])
    })
    return holidays


def main():
    """Run full test suite."""
    logger.info("=" * 60)
    logger.info("KAGGLE-PROPHET HYBRID TEST SUITE")
    logger.info("=" * 60)
    
    # 1. Create sample data
    logger.info("\n[TEST] Step 1: Creating sample data...")
    X_train, df_train, y_train = create_sample_data(n_samples=500, n_features=44)
    
    # Split into train/val/test
    split_idx = int(len(X_train) * 0.8)
    val_idx = int(len(X_train) * 0.9)
    
    X_train_split = X_train.iloc[:split_idx]
    X_val_split = X_train.iloc[split_idx:val_idx]
    X_test_split = X_train.iloc[val_idx:]
    
    y_train_split = y_train.iloc[:split_idx]
    y_val_split = y_train.iloc[split_idx:val_idx]
    y_test_split = y_train.iloc[val_idx:]
    
    df_train_split = df_train.iloc[:split_idx]
    df_val_split = df_train.iloc[split_idx:val_idx]
    df_test_split = df_train.iloc[val_idx:]
    
    logger.info(f"  Train: {len(X_train_split)}, Val: {len(X_val_split)}, Test: {len(X_test_split)}")
    
    # 2. Create custom holidays
    logger.info("\n[TEST] Step 2: Creating custom holidays...")
    custom_holidays = create_custom_holidays()
    logger.info(f"  Created {len(custom_holidays)} custom holidays")
    
    # 3. Initialize and train model
    logger.info("\n[TEST] Step 3: Initializing and training Kaggle-Prophet Hybrid...")
    try:
        model = KaggleProphetHybrid(
            transformer_model=None,  # Optional transformer
            weights=[0.40, 0.30, 0.20, 0.10],  # Transformer, XGBoost, BiLSTM, Prophet
            sequence_length=30,
            prophet_regressors=['rsi', 'macd'],  # Add RSI and MACD as regressors
            custom_holidays=custom_holidays,
            use_uncertainty_intervals=True,
            enable_multiscale=True
        )
        
        logger.info("  Training model...")
        model.fit(
            X_train_split,
            y_train_split,
            df_ohlcv=df_train_split,
            epochs=10,  # Reduced for testing
            batch_size=32,
            verbose=0
        )
        
        logger.info("  ✅ Model training complete")
        
        # 4. Test predictions
        logger.info("\n[TEST] Step 4: Testing predictions...")
        signals, confidence = model.predict(X_test_split, df_ohlcv_test=df_test_split)
        logger.info(f"  Generated {len(signals)} predictions")
        logger.info(f"  Signal distribution: Buy={np.sum(signals==1)}, Hold={np.sum(signals==0)}, Sell={np.sum(signals==-1)}")
        logger.info(f"  Confidence: mean={np.mean(confidence):.3f}, std={np.std(confidence):.3f}")
        
        # 5. Tune Prophet weight
        logger.info("\n[TEST] Step 5: Tuning Prophet weight...")
        best_weight, best_metrics = tune_prophet_weight(
            model,
            X_val_split.values,
            y_val_split.values,
            df_val_split,
            weight_range=(0.05, 0.25),
            n_trials=5,  # Reduced for testing
            metric='mae'
        )
        logger.info(f"  Best Prophet weight: {best_weight:.3f}")
        
        # Update model with best weight
        other_weights = model.weights[:3]
        other_sum = sum(other_weights)
        if other_sum > 0:
            normalized_others = [(w / other_sum) * (1 - best_weight) for w in other_weights]
            model.weights = normalized_others + [best_weight]
        
        # 6. Benchmark
        logger.info("\n[TEST] Step 6: Running benchmark...")
        benchmark_results = benchmark_model(
            model,
            X_test_split.values,
            y_test_split.values,
            df_test_split,
            return_breakdown=True
        )
        
        # 7. Print report
        logger.info("\n[TEST] Step 7: Generating report...")
        report = format_benchmark_report(benchmark_results)
        print("\n" + report)
        
        logger.info("\n✅ Test suite complete!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

