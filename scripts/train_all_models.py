#!/usr/bin/env python3
"""
Model Retraining Script
Train Kaggle-Prophet, Ensemble, and XGBoost with current feature pipeline (66+ features).
Ensures models are aligned with actual generated features from ultimate_feature_engineer.py.
"""

import sys
import os
import logging
from pathlib import Path
import pandas as pd
import joblib
import numpy as np
from datetime import datetime

# Add project directories to path (critical for multi-dir projects)
project_root = Path(__file__).parent.parent.absolute()
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / 'main_production_system'))
sys.path.insert(0, str(project_root / 'core'))

# Try multiple import paths for compatibility
try:
    from main_production_system.dashboard.core.feature_engine import engineer_features
except ImportError:
    from dashboard.core.feature_engine import engineer_features

try:
    from main_production_system.core.hybrid_ensemble import HybridEnsemble
except ImportError:
    try:
        from core.hybrid_ensemble import HybridEnsemble
    except ImportError:
        HybridEnsemble = None  # Will skip ensemble training if not available

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def prepare_features_for_training(df: pd.DataFrame) -> tuple:
    """
    Prepare features for training by separating features from OHLCV.
    
    Returns:
        Tuple of (X_features, y_target, df_processed)
    """
    logger.info(f"[TRAIN] Preparing features from {len(df)} rows, {len(df.columns)} columns")
    
    # Drop OHLCV and Date columns for X features
    drop_cols = ['Date', 'Open', 'High', 'Low', 'Close', 'Volume']
    feature_cols = [col for col in df.columns if col not in drop_cols]
    
    X = df[feature_cols].copy()
    
    # Create target: 1 if next close > current close (buy signal), -1 if < (sell signal), 0 hold
    if 'Close' in df.columns:
        close_prices = df['Close'].values
        # Shift close to get next period
        next_close = np.roll(close_prices, -1)
        next_close[-1] = close_prices[-1]  # Last row: no future data, use current
        
        # Calculate returns
        returns = (next_close - close_prices) / close_prices
        
        # Thresholds for signals (0.5% moves)
        buy_threshold = 0.005
        sell_threshold = -0.005
        
        y = np.where(returns > buy_threshold, 1,  # Buy
                    np.where(returns < sell_threshold, -1,  # Sell
                            0))  # Hold
        
        logger.info(f"[TRAIN] Target distribution: BUY={np.sum(y==1)}, HOLD={np.sum(y==0)}, SELL={np.sum(y==-1)}")
    else:
        logger.error("[TRAIN] No 'Close' column for target generation")
        y = np.zeros(len(df))
    
    # Remove NaN rows
    mask = ~(X.isna().any(axis=1) | pd.isna(y))
    X_clean = X[mask].copy()
    y_clean = y[mask]
    
    dropped = len(X) - len(X_clean)
    if dropped > 0:
        logger.warning(f"[TRAIN] Dropped {dropped} rows with NaN ({dropped/len(X)*100:.1f}%)")
    
    logger.info(f"[TRAIN] ✅ Prepared: X={X_clean.shape}, y={len(y_clean)}")
    return X_clean, y_clean, df


def train_xgboost(X: pd.DataFrame, y: np.ndarray, save_path: str = None):
    """Train XGBoost model with current features."""
    import xgboost as xgb
    
    logger.info(f"[XGBoost] Training on {len(X)} samples, {X.shape[1]} features")
    
    # Split train/test (80/20)
    split_idx = int(len(X) * 0.8)
    X_train, X_test = X[:split_idx], X[split_idx:]
    y_train, y_test = y[:split_idx], y[split_idx:]
    
    # Train model
    model = xgb.XGBClassifier(
        n_estimators=200,
        max_depth=6,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        objective='multi:softmax',
        num_class=3,  # Buy, Hold, Sell
        eval_metric='mlogloss',
        random_state=42
    )
    
    logger.info("[XGBoost] Fitting model...")
    model.fit(X_train, y_train + 1, eval_set=[(X_test, y_test + 1)], verbose=False)  # Shift y to 0,1,2 for XGBoost
    
    # Evaluate
    train_acc = model.score(X_train, y_train + 1)
    test_acc = model.score(X_test, y_test + 1)
    
    logger.info(f"[XGBoost] ✅ Trained: train_acc={train_acc:.3f}, test_acc={test_acc:.3f}")
    logger.info(f"[XGBoost] Model expects {model.n_features_in_} features")
    
    # Save model
    if save_path is None:
        save_path = project_root / 'main_production_system' / 'models' / 'xgboost_advanced_directional_model.pkl'
    else:
        save_path = Path(save_path)
    
    save_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, save_path)
    logger.info(f"[XGBoost] Saved to {save_path}")
    
    return model


def train_ensemble(X: pd.DataFrame, y: np.ndarray, ohlcv_df: pd.DataFrame = None, save_path: str = None):
    """Train HybridEnsemble model."""
    logger.info(f"[Ensemble] Training on {len(X)} samples, {X.shape[1]} features")
    
    # Convert X to DataFrame with datetime index if possible
    if ohlcv_df is not None and 'Date' in ohlcv_df.columns:
        dates = pd.to_datetime(ohlcv_df['Date'].values[-len(X):])
        X_indexed = X.copy()
        X_indexed.index = dates
    else:
        X_indexed = X.copy()
        X_indexed.index = pd.date_range(end=datetime.now(), periods=len(X), freq='D')
    
    # Split train/test
    split_idx = int(len(X_indexed) * 0.8)
    X_train, X_test = X_indexed[:split_idx], X_indexed[split_idx:]
    y_train, y_test = y[:split_idx], y[split_idx:]
    
    # Initialize ensemble
    ensemble = HybridEnsemble(
        n_estimators=100,
        max_depth=6,
        learning_rate=0.05
    )
    
    logger.info("[Ensemble] Fitting model...")
    ensemble.fit(X_train, y_train)
    
    # Evaluate
    y_pred_train = ensemble.predict(X_train.values)
    y_pred_test = ensemble.predict(X_test.values)
    
    train_acc = np.mean(y_pred_train == y_train)
    test_acc = np.mean(y_pred_test == y_test)
    
    logger.info(f"[Ensemble] ✅ Trained: train_acc={train_acc:.3f}, test_acc={test_acc:.3f}")
    
    # Save model
    if save_path is None:
        save_path = project_root / 'main_production_system' / 'models' / 'hybrid_ensemble.pkl'
    else:
        save_path = Path(save_path)
    
    save_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(ensemble, save_path)
    logger.info(f"[Ensemble] Saved to {save_path}")
    
    return ensemble


def main():
    """Main training pipeline."""
    logger.info("=" * 80)
    logger.info("Starting Model Retraining Pipeline")
    logger.info("=" * 80)
    
    # Step 1: Load data (CRWD 1 year) using yfinance directly
    logger.info("[PIPELINE] Step 1/4: Loading data (CRWD, 1 year)...")
    
    try:
        import yfinance as yf
        ticker = yf.Ticker('CRWD')
        df_ohlcv = ticker.history(period='1y', interval='1d')
        df_ohlcv = df_ohlcv.reset_index()
        
        # Standardize column names
        rename_map = {col: col.capitalize() for col in df_ohlcv.columns}
        df_ohlcv = df_ohlcv.rename(columns=rename_map)
        
        if 'Date' not in df_ohlcv.columns:
            if 'Datetime' in df_ohlcv.columns:
                df_ohlcv['Date'] = df_ohlcv['Datetime']
            elif df_ohlcv.index.name == 'Date' or 'date' in str(df_ohlcv.index.name).lower():
                df_ohlcv['Date'] = df_ohlcv.index
        
        logger.info(f"[PIPELINE] Loaded {len(df_ohlcv)} rows from yfinance")
    except Exception as e:
        logger.error(f"[PIPELINE] Failed to load data: {e}")
        return
    
    if df_ohlcv is None or len(df_ohlcv) < 100:
        logger.error("[PIPELINE] Insufficient data for training (need 100+ rows)")
        return
    
    # Step 2: Engineer features
    logger.info("[PIPELINE] Step 2/4: Engineering features...")
    df_features = engineer_features(
        df_ohlcv,
        feature_set='all',
        normalize=True,
        add_lags=True,
        lag_periods=[1, 2, 3, 5, 10]
    )
    logger.info(f"[PIPELINE] Generated {df_features.shape[1]} columns ({len(df_features)} rows)")
    
    # Step 3: Prepare features for training
    logger.info("[PIPELINE] Step 3/4: Preparing features for training...")
    X, y, df_processed = prepare_features_for_training(df_features)
    
    if len(X) < 100:
        logger.error("[PIPELINE] Insufficient clean samples for training")
        return
    
    # Step 4: Train models + Fit GARCH volatility
    logger.info("[PIPELINE] Step 4/4: Training models + Fitting GARCH volatility blend...")
    
    # Train XGBoost
    logger.info("\n" + "=" * 80)
    xgb_model = train_xgboost(X, y)
    
    # Train Ensemble
    logger.info("\n" + "=" * 80)
    ensemble_model = train_ensemble(X, y, ohlcv_df=df_features)

    # Fit GARCH volatility (ES + Stock blend)
    logger.info("\n" + "=" * 80)
    logger.info("[GARCH] Fitting ES GARCH(1,1) + stock volatility blend (70/30)...")
    try:
        from main_production_system.dashboard.core.model_manager import fit_garch_vol
        # Prepare stock daily data (ensure Close present)
        df_stock_daily = df_ohlcv.copy()
        if 'Close' not in df_stock_daily.columns and 'close' in df_stock_daily.columns:
            df_stock_daily['Close'] = df_stock_daily['close']
        garch_result = fit_garch_vol(df_stock=df_stock_daily, df_es=None, lookback=252, horizon=5)
        if garch_result:
            logger.info(
                f"[GARCH] ✅ ES={garch_result.get('es_vol',0):.2%}, "
                f"Stock={garch_result.get('stock_vol',0):.2%}, Blended={garch_result.get('vol_forecast',0):.2%}"
            )
            # Persist GARCH summary alongside models
            models_dir = project_root / 'main_production_system' / 'models'
            models_dir.mkdir(parents=True, exist_ok=True)
            garch_path = models_dir / 'garch_vol_blend_summary.pkl'
            joblib.dump(garch_result, garch_path)
            logger.info(f"[GARCH] Saved summary to {garch_path}")
        else:
            logger.warning("[GARCH] No result returned - skipping save")
    except Exception as e:
        logger.warning(f"[GARCH] Fitting failed (non-critical): {e}")
    
    # Summary
    logger.info("\n" + "=" * 80)
    logger.info("✅ TRAINING COMPLETE")
    logger.info("=" * 80)
    logger.info(f"Features: {X.shape[1]} columns")
    logger.info(f"Samples: {len(X)} rows")
    logger.info(f"XGBoost: Trained and saved")
    logger.info(f"Ensemble: Trained and saved")
    logger.info(f"GARCH: {'Saved' if 'garch_result' in locals() else 'Not Available'}")
    logger.info("\nModels (with volatility blend) are ready for inference with current feature pipeline!")
    logger.info("=" * 80)


if __name__ == '__main__':
    main()
