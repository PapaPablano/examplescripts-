#!/usr/bin/env python3
"""
SOFI Alternative Approaches

Since the price prediction model shows poor generalization (48.31% test accuracy),
this script implements three alternative approaches for SOFI:

1. Returns Prediction (regression on percentage changes)
2. Binary Direction Classification (UP/DOWN)
3. Sector-Specific Features (banking/financial indicators)
"""

import pandas as pd
import numpy as np
import logging
from pathlib import Path
import sys
import xgboost as xgb
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import mean_absolute_error, mean_squared_error, accuracy_score, classification_report
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
import joblib
import json
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_sofi_data() -> pd.DataFrame:
    """Load SOFI engineered data."""
    csv_file = "engineered_NASDAQ_SOFI.csv"
    
    if not Path(csv_file).exists():
        raise FileNotFoundError(f"File not found: {csv_file}")
    
    logger.info(f"Loading SOFI data from {csv_file}")
    df = pd.read_csv(csv_file)
    
    # Ensure timestamp column
    if 'timestamp' not in df.columns:
        df['timestamp'] = pd.date_range(start='2020-01-01', periods=len(df), freq='D')
        df = df.set_index('timestamp')
    else:
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.set_index('timestamp')
    
    return df


def create_sector_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create banking/financial sector-specific features."""
    logger.info("Creating sector-specific features...")
    
    # Basic price features
    df['close_lag_1'] = df['close'].shift(1)
    df['close_lag_2'] = df['close'].shift(2)
    df['close_lag_5'] = df['close'].shift(5)
    
    # Returns
    df['close_return_1'] = df['close'].pct_change(1)
    df['close_return_5'] = df['close'].pct_change(5)
    df['close_return_10'] = df['close'].pct_change(10)
    
    # Moving averages
    df['close_ma_5'] = df['close'].rolling(5).mean()
    df['close_ma_10'] = df['close'].rolling(10).mean()
    df['close_ma_20'] = df['close'].rolling(20).mean()
    
    # Volatility (banking stocks are sensitive to volatility)
    df['close_std_5'] = df['close'].rolling(5).std()
    df['close_std_10'] = df['close'].rolling(10).std()
    df['close_std_20'] = df['close'].rolling(20).std()
    
    # Volume features (important for financial stocks)
    if 'volume' in df.columns or 'Volume' in df.columns:
        vol_col = 'volume' if 'volume' in df.columns else 'Volume'
        df['volume_ma_5'] = df[vol_col].rolling(5).mean()
        df['volume_ma_10'] = df[vol_col].rolling(10).mean()
        df['volume_ratio'] = df[vol_col] / df[vol_col].rolling(10).mean()
    
    # Technical indicators (banking stocks respond to technicals)
    df['rsi_14'] = calculate_rsi(df['close'], 14)
    df['macd'] = calculate_macd(df['close'])
    df['bollinger_position'] = (df['close'] - df['close'].rolling(20).mean()) / (df['close'].rolling(20).std() * 2)
    
    # Mock sector indicators (in real implementation, these would be external data)
    # For now, create synthetic indicators based on price patterns
    df['treasury_10y_yield'] = create_synthetic_treasury_yield(df['close'])
    df['fed_funds_rate'] = create_synthetic_fed_rate(df['close'])
    df['financial_sector_etf'] = create_synthetic_xlf(df['close'])
    
    return df


def calculate_rsi(prices: pd.Series, window: int = 14) -> pd.Series:
    """Calculate RSI indicator."""
    delta = prices.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi


def calculate_macd(prices: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.Series:
    """Calculate MACD indicator."""
    ema_fast = prices.ewm(span=fast).mean()
    ema_slow = prices.ewm(span=slow).mean()
    macd = ema_fast - ema_slow
    return macd


def create_synthetic_treasury_yield(prices: pd.Series) -> pd.Series:
    """Create synthetic 10-year treasury yield (inversely correlated with stock prices)."""
    # In real implementation, this would be actual treasury data
    base_yield = 2.5  # Base yield around 2.5%
    price_volatility = prices.pct_change().rolling(20).std()
    yield_adjustment = price_volatility * 100  # Higher volatility = higher yield
    return base_yield + yield_adjustment.fillna(0)


def create_synthetic_fed_rate(prices: pd.Series) -> pd.Series:
    """Create synthetic fed funds rate (affects banking sector)."""
    # In real implementation, this would be actual fed rate data
    base_rate = 0.25  # Base rate around 0.25%
    price_trend = prices.rolling(50).mean().pct_change()
    rate_adjustment = price_trend * 50  # Price trend affects rate expectations
    return base_rate + rate_adjustment.fillna(0)


def create_synthetic_xlf(prices: pd.Series) -> pd.Series:
    """Create synthetic XLF (financial sector ETF) performance."""
    # In real implementation, this would be actual XLF data
    # XLF typically moves with financial stocks but with different volatility
    return prices.pct_change().rolling(5).mean() * 0.8  # Slightly less volatile than individual stock


def approach_1_returns_prediction(df: pd.DataFrame) -> dict:
    """Approach 1: Predict returns instead of absolute prices."""
    logger.info("=" * 70)
    logger.info("APPROACH 1: RETURNS PREDICTION")
    logger.info("=" * 70)
    
    # Create target as next period return
    df['target'] = df['close'].pct_change().shift(-1)
    
    # Create features
    df_features = create_sector_features(df)
    
    # Select feature columns
    exclude_cols = ['target', 'timestamp', 'time', 'open', 'high', 'low', 'close', 'volume', 'Volume']
    feature_cols = [col for col in df_features.columns if col not in exclude_cols]
    
    # Prepare data
    train_data = df_features[feature_cols + ['target']].dropna()
    X = train_data.drop('target', axis=1)
    y = train_data['target']
    
    # Time-based split (70/30)
    split_idx = int(len(train_data) * 0.7)
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]
    
    logger.info(f"Training data: {len(X_train)} samples, {len(feature_cols)} features")
    
    # Train Random Forest (better for returns prediction)
    model = RandomForestRegressor(
        n_estimators=100,
        max_depth=6,
        min_samples_split=20,
        min_samples_leaf=10,
        random_state=42,
        n_jobs=-1
    )
    
    model.fit(X_train, y_train)
    
    # Predictions
    y_pred_train = model.predict(X_train)
    y_pred_test = model.predict(X_test)
    
    # Metrics
    train_mae = mean_absolute_error(y_train, y_pred_train)
    test_mae = mean_absolute_error(y_test, y_pred_test)
    train_rmse = np.sqrt(mean_squared_error(y_train, y_pred_train))
    test_rmse = np.sqrt(mean_squared_error(y_test, y_pred_test))
    
    # Directional accuracy
    train_dir_acc = calculate_directional_accuracy(y_train.values, y_pred_train)
    test_dir_acc = calculate_directional_accuracy(y_test.values, y_pred_test)
    
    logger.info(f"Train MAE: {train_mae:.6f}")
    logger.info(f"Test MAE: {test_mae:.6f}")
    logger.info(f"Train RMSE: {train_rmse:.6f}")
    logger.info(f"Test RMSE: {test_rmse:.6f}")
    logger.info(f"Train Directional Accuracy: {train_dir_acc:.2f}%")
    logger.info(f"Test Directional Accuracy: {test_dir_acc:.2f}%")
    
    # Save model
    model_file = "models/sofi_returns_prediction.pkl"
    Path("models").mkdir(exist_ok=True)
    joblib.dump(model, model_file)
    logger.info(f"✓ Model saved to: {model_file}")
    
    return {
        'approach': 'returns_prediction',
        'train_mae': train_mae,
        'test_mae': test_mae,
        'train_dir_acc': train_dir_acc,
        'test_dir_acc': test_dir_acc,
        'model_file': model_file
    }


def approach_2_binary_classification(df: pd.DataFrame) -> dict:
    """Approach 2: Binary direction classification (UP/DOWN)."""
    logger.info("=" * 70)
    logger.info("APPROACH 2: BINARY DIRECTION CLASSIFICATION")
    logger.info("=" * 70)
    
    # Create target as binary direction (1 = UP, 0 = DOWN)
    df['target'] = (df['close'].shift(-1) > df['close']).astype(int)
    
    # Create features
    df_features = create_sector_features(df)
    
    # Select feature columns
    exclude_cols = ['target', 'timestamp', 'time', 'open', 'high', 'low', 'close', 'volume', 'Volume']
    feature_cols = [col for col in df_features.columns if col not in exclude_cols]
    
    # Prepare data
    train_data = df_features[feature_cols + ['target']].dropna()
    X = train_data.drop('target', axis=1)
    y = train_data['target']
    
    # Time-based split (70/30)
    split_idx = int(len(train_data) * 0.7)
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]
    
    logger.info(f"Training data: {len(X_train)} samples, {len(feature_cols)} features")
    logger.info(f"Class distribution: {y.value_counts().to_dict()}")
    
    # Train Random Forest Classifier
    model = RandomForestClassifier(
        n_estimators=100,
        max_depth=6,
        min_samples_split=20,
        min_samples_leaf=10,
        random_state=42,
        n_jobs=-1,
        class_weight='balanced'  # Handle class imbalance
    )
    
    model.fit(X_train, y_train)
    
    # Predictions
    y_pred_train = model.predict(X_train)
    y_pred_test = model.predict(X_test)
    
    # Metrics
    train_acc = accuracy_score(y_train, y_pred_train)
    test_acc = accuracy_score(y_test, y_pred_test)
    
    logger.info(f"Train Accuracy: {train_acc:.4f}")
    logger.info(f"Test Accuracy: {test_acc:.4f}")
    
    # Classification report
    logger.info("\nTest Set Classification Report:")
    logger.info(classification_report(y_test, y_pred_test))
    
    # Save model
    model_file = "models/sofi_binary_classification.pkl"
    joblib.dump(model, model_file)
    logger.info(f"✓ Model saved to: {model_file}")
    
    return {
        'approach': 'binary_classification',
        'train_accuracy': train_acc,
        'test_accuracy': test_acc,
        'model_file': model_file
    }


def approach_3_sector_ensemble(df: pd.DataFrame) -> dict:
    """Approach 3: Ensemble with sector-specific features."""
    logger.info("=" * 70)
    logger.info("APPROACH 3: SECTOR-SPECIFIC ENSEMBLE")
    logger.info("=" * 70)
    
    # Create multiple targets for ensemble
    df['price_target'] = df['close'].shift(-1)
    df['return_target'] = df['close'].pct_change().shift(-1)
    df['direction_target'] = (df['close'].shift(-1) > df['close']).astype(int)
    
    # Create comprehensive sector features
    df_features = create_sector_features(df)
    
    # Select sector-specific features
    sector_features = [
        'close_lag_1', 'close_lag_2', 'close_lag_5',
        'close_return_1', 'close_return_5', 'close_return_10',
        'close_ma_5', 'close_ma_10', 'close_ma_20',
        'close_std_5', 'close_std_10', 'close_std_20',
        'rsi_14', 'macd', 'bollinger_position',
        'treasury_10y_yield', 'fed_funds_rate', 'financial_sector_etf'
    ]
    
    # Filter to available features
    available_features = [f for f in sector_features if f in df_features.columns]
    
    # Prepare data
    train_data = df_features[available_features + ['price_target', 'return_target', 'direction_target']].dropna()
    X = train_data[available_features]
    
    # Time-based split (70/30)
    split_idx = int(len(train_data) * 0.7)
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    
    # Train ensemble of models
    models = {}
    results = {}
    
    # 1. Price prediction model
    y_price_train = train_data['price_target'].iloc[:split_idx]
    y_price_test = train_data['price_target'].iloc[split_idx:]
    
    price_model = RandomForestRegressor(n_estimators=50, max_depth=4, random_state=42)
    price_model.fit(X_train, y_price_train)
    price_pred = price_model.predict(X_test)
    price_mae = mean_absolute_error(y_price_test, price_pred)
    
    # 2. Returns prediction model
    y_return_train = train_data['return_target'].iloc[:split_idx]
    y_return_test = train_data['return_target'].iloc[split_idx:]
    
    return_model = RandomForestRegressor(n_estimators=50, max_depth=4, random_state=42)
    return_model.fit(X_train, y_return_train)
    return_pred = return_model.predict(X_test)
    return_mae = mean_absolute_error(y_return_test, return_pred)
    
    # 3. Direction classification model
    y_dir_train = train_data['direction_target'].iloc[:split_idx]
    y_dir_test = train_data['direction_target'].iloc[split_idx:]
    
    dir_model = RandomForestClassifier(n_estimators=50, max_depth=4, random_state=42)
    dir_model.fit(X_train, y_dir_train)
    dir_pred = dir_model.predict(X_test)
    dir_acc = accuracy_score(y_dir_test, dir_pred)
    
    logger.info(f"Price Prediction MAE: {price_mae:.4f}")
    logger.info(f"Returns Prediction MAE: {return_mae:.6f}")
    logger.info(f"Direction Classification Accuracy: {dir_acc:.4f}")
    
    # Save ensemble models
    ensemble_dir = Path("models/sofi_ensemble")
    ensemble_dir.mkdir(exist_ok=True)
    
    joblib.dump(price_model, ensemble_dir / "price_model.pkl")
    joblib.dump(return_model, ensemble_dir / "return_model.pkl")
    joblib.dump(dir_model, ensemble_dir / "direction_model.pkl")
    
    logger.info(f"✓ Ensemble models saved to: {ensemble_dir}")
    
    return {
        'approach': 'sector_ensemble',
        'price_mae': price_mae,
        'return_mae': return_mae,
        'direction_accuracy': dir_acc,
        'models_dir': str(ensemble_dir)
    }


def calculate_directional_accuracy(y_true, y_pred):
    """Calculate directional accuracy percentage."""
    if len(y_true) < 2 or len(y_pred) < 2:
        return 0.0
    
    true_direction = np.sign(np.diff(y_true))
    pred_direction = np.sign(np.diff(y_pred))
    
    correct = np.sum(true_direction == pred_direction)
    total = len(true_direction)
    
    return (correct / total) * 100 if total > 0 else 0.0


def main():
    """Main function to test all three approaches."""
    logger.info("SOFI ALTERNATIVE APPROACHES TESTING")
    logger.info("=" * 70)
    
    # Load data
    df = load_sofi_data()
    
    # Test all approaches
    results = {}
    
    try:
        # Approach 1: Returns prediction
        results['returns'] = approach_1_returns_prediction(df.copy())
        
        # Approach 2: Binary classification
        results['binary'] = approach_2_binary_classification(df.copy())
        
        # Approach 3: Sector ensemble
        results['ensemble'] = approach_3_sector_ensemble(df.copy())
        
        # Summary
        logger.info("\n" + "=" * 70)
        logger.info("APPROACH COMPARISON SUMMARY")
        logger.info("=" * 70)
        
        for approach, result in results.items():
            logger.info(f"\n{approach.upper()}:")
            for key, value in result.items():
                if key != 'model_file' and key != 'models_dir':
                    logger.info(f"  {key}: {value}")
        
        # Save results
        results_file = "models/sofi_alternative_results.json"
        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        
        logger.info(f"\n✓ Results saved to: {results_file}")
        
        return True
        
    except Exception as e:
        logger.error(f"Error in alternative approaches: {e}")
        return False


if __name__ == "__main__":
    success = main()
    
    if success:
        logger.info("\n✅ SOFI alternative approaches completed successfully!")
    else:
        logger.error("\n❌ SOFI alternative approaches failed!")
        exit(1)
