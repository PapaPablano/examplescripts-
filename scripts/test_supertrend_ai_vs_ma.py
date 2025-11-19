"""A/B test: Compare SuperTrend AI vs Traditional Moving Averages.

Tests the hypothesis that SuperTrend AI provides better predictive features
than traditional moving averages due to its adaptive nature and AI-driven
parameter optimization.
"""

from __future__ import annotations

import sys
from pathlib import Path
import pandas as pd
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from option_analysis.modeling import ModelTrainer
from option_analysis.supertrend_ai import calculate_supertrend_ai_features


def load_and_prepare_data(csv_path: str) -> pd.DataFrame:
    """Load data and prepare features."""
    df = pd.read_csv(csv_path)
    
    # Handle column names
    df = df.rename(columns={
        'Open': 'open', 'High': 'high', 'Low': 'low',
        'Close': 'close', 'Volume': 'volume'
    })
    
    # Handle timestamp
    if 'timestamp' not in df.columns:
        if 'time' in df.columns:
            df['timestamp'] = pd.to_datetime(df['time'], unit='s')
            df = df.drop(columns=['time'])
        else:
            raise ValueError("CSV must have 'timestamp' or 'time' column")
    
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df = df.sort_values('timestamp').reset_index(drop=True)
    
    # Ensure numeric
    for col in ['open', 'high', 'low', 'close', 'volume']:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    # Keep only essential columns
    essential = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
    df = df[[col for col in essential if col in df.columns]].copy()
    
    df['target'] = df['close'].shift(-1).ffill()
    return df.dropna(subset=['open', 'high', 'low', 'close', 'target'])


def create_base_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create core price/volume features (used by both configs)."""
    result = df.copy()
    close = df['close']
    
    # Price lags
    for lag in [1, 2, 5]:
        result[f'close_lag_{lag}'] = close.shift(lag)
    
    # Returns
    for window in [1, 5, 10]:
        result[f'close_return_{window}'] = close.pct_change(periods=window)
    
    # Volatility
    for window in [5, 10, 20]:
        result[f'close_std_{window}'] = close.shift(1).rolling(window).std()
    
    # RSI
    delta = close.diff()
    up = delta.clip(lower=0)
    down = -delta.clip(upper=0)
    avg_gain = up.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    avg_loss = down.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss
    result['close_rsi_14'] = (100 - (100 / (1 + rs))).shift(1)
    
    # MACD
    ema_fast = close.ewm(span=12, adjust=False).mean().shift(1)
    ema_slow = close.ewm(span=26, adjust=False).mean().shift(1)
    result['close_macd'] = ema_fast - ema_slow
    result['close_macd_signal'] = (ema_fast - ema_slow).ewm(span=9, adjust=False).mean().shift(1)
    
    # Bollinger Bands
    shifted = close.shift(1)
    mean = shifted.rolling(20).mean()
    std = shifted.rolling(20).std()
    result['close_bollinger_upper'] = mean + 2.0 * std
    result['close_bollinger_lower'] = mean - 2.0 * std
    
    return result


def create_ma_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create traditional moving average features."""
    result = df.copy()
    close = df['close']
    
    # Multiple timeframe MAs
    for window in [5, 10, 20, 50]:
        shifted = close.shift(1)
        result[f'close_ma_{window}'] = shifted.rolling(window).mean()
        
        # MA distance
        result[f'close_ma_{window}_dist'] = close - result[f'close_ma_{window}']
        
        # MA slope (rate of change)
        ma = result[f'close_ma_{window}']
        result[f'close_ma_{window}_slope'] = ma.diff(periods=5)
    
    # MA crossovers (binary signals)
    result['ma_cross_5_20'] = (
        (result['close_ma_5'] > result['close_ma_20']).astype(int)
    )
    result['ma_cross_10_50'] = (
        (result['close_ma_10'] > result['close_ma_50']).astype(int)
    )
    
    return result


def create_supertrend_ai_features_wrapper(df: pd.DataFrame) -> pd.DataFrame:
    """Create SuperTrend AI features."""
    result = df.copy()
    
    print("  Calculating SuperTrend AI (may take a moment)...")
    st_features = calculate_supertrend_ai_features(
        df,
        atr_length=10,
        min_mult=1.0,
        max_mult=5.0,
        step=0.5,
        perf_alpha=10.0,
        from_cluster='Best',
    )
    
    # Shift to prevent leakage
    for col in st_features.columns:
        result[col] = st_features[col].shift(1)
    
    print(f"  Generated {len(st_features.columns)} SuperTrend AI features")
    return result


def train_and_evaluate(df: pd.DataFrame, config_name: str) -> dict:
    """Train model and return metrics."""
    # Remove non-feature columns
    exclude_cols = ['timestamp', 'target', 'open', 'high', 'low', 'close', 'volume']
    feature_cols = [c for c in df.columns if c not in exclude_cols]
    
    # Clean data
    df_clean = df[feature_cols + ['target']].dropna()
    
    if len(df_clean) < 100:
        raise ValueError(f"Insufficient data: {len(df_clean)} rows after cleaning")
    
    # Time-based split (70/30)
    split_idx = int(len(df_clean) * 0.7)
    train = df_clean.iloc[:split_idx]
    test = df_clean.iloc[split_idx:]
    
    print(f"  Train: {len(train)} samples, Test: {len(test)} samples")
    print(f"  Features: {len(feature_cols)}")
    
    # Train XGBoost
    trainer = ModelTrainer(
        params={
            'n_estimators': 100,
            'max_depth': 4,
            'learning_rate': 0.1,
            'subsample': 0.8,
            'random_state': 42,
            'n_jobs': -1,
            'verbosity': 0,
        },
        target_col='target'
    )
    
    model = trainer.train(train)
    
    # Predict
    X_test = test[feature_cols]
    y_test = test['target'].values
    y_pred = model.predict(X_test)
    
    # Metrics
    mse = np.mean((y_test - y_pred) ** 2)
    rmse = np.sqrt(mse)
    mae = np.mean(np.abs(y_test - y_pred))
    mape = np.mean(np.abs((y_test - y_pred) / (y_test + 1e-8))) * 100
    r2 = 1 - (np.sum((y_test - y_pred) ** 2) / np.sum((y_test - y_test.mean()) ** 2))
    
    # Direction accuracy
    actual_dir = np.sign(np.diff(y_test, prepend=y_test[0]))
    pred_dir = np.sign(np.diff(y_pred, prepend=y_pred[0]))
    dir_acc = (actual_dir == pred_dir).mean()
    
    # Feature importance
    feature_importance = dict(zip(feature_cols, model.feature_importances_))
    
    # Top features
    top_10 = sorted(feature_importance.items(), key=lambda x: x[1], reverse=True)[:10]
    
    # SuperTrend AI or MA importance
    target_features = [
        f for f in feature_cols
        if 'supertrend_ai' in f or 'ma_' in f
    ]
    target_importance = {
        f: feature_importance[f] for f in target_features
    }
    total_target_importance = sum(target_importance.values())
    
    return {
        'config': config_name,
        'num_features': len(feature_cols),
        'target_features': len(target_features),
        'mse': mse,
        'rmse': rmse,
        'mae': mae,
        'mape': mape,
        'r2': r2,
        'direction_acc': dir_acc,
        'top_10_features': top_10,
        'target_importance': target_importance,
        'total_target_importance': total_target_importance,
    }


def run_comparison(csv_path: str, symbol: str) -> dict:
    """Run A/B comparison for a dataset."""
    print(f"\n{'=' * 80}")
    print(f"TESTING: {symbol} ({csv_path})")
    print(f"{'=' * 80}")
    
    df = load_and_prepare_data(csv_path)
    print(f"Loaded {len(df)} rows")
    
    # Create base features (same for both)
    df_base = create_base_features(df)
    
    # Configuration 1: Traditional Moving Averages
    print("\nConfiguration 1: TRADITIONAL MOVING AVERAGES...")
    df_ma = create_ma_features(df_base)
    results_ma = train_and_evaluate(df_ma, "Moving Averages")
    
    # Configuration 2: SuperTrend AI
    print("\nConfiguration 2: SUPERTREND AI...")
    df_st = create_supertrend_ai_features_wrapper(df_base)
    results_st = train_and_evaluate(df_st, "SuperTrend AI")
    
    return {
        'symbol': symbol,
        'ma': results_ma,
        'supertrend_ai': results_st,
    }


def display_results(results: dict) -> None:
    """Display comparison results."""
    symbol = results['symbol']
    r1 = results['ma']
    r2 = results['supertrend_ai']
    
    print(f"\n{'=' * 80}")
    print(f"RESULTS: {symbol}")
    print(f"{'=' * 80}")
    
    print(f"\nCONFIGURATION 1: TRADITIONAL MOVING AVERAGES")
    print(f"{'-' * 80}")
    print(f"Features: {r1['num_features']} total ({r1['target_features']} MA-related)")
    print(f"RMSE: {r1['rmse']:.4f}")
    print(f"MAE: {r1['mae']:.4f} (MAPE: {r1['mape']:.2f}%)")
    print(f"R²: {r1['r2']:.4f}")
    print(f"Direction Accuracy: {r1['direction_acc']:.2%}")
    print(f"MA Features Total Importance: {r1['total_target_importance']:.4f}")
    
    print(f"\nTop 5 MA Features:")
    ma_top = sorted(r1['target_importance'].items(), key=lambda x: x[1], reverse=True)[:5]
    for feat, imp in ma_top:
        print(f"  {feat}: {imp:.4f}")
    
    print(f"\nCONFIGURATION 2: SUPERTREND AI")
    print(f"{'-' * 80}")
    print(f"Features: {r2['num_features']} total ({r2['target_features']} SuperTrend AI)")
    print(f"RMSE: {r2['rmse']:.4f}")
    print(f"MAE: {r2['mae']:.4f} (MAPE: {r2['mape']:.2f}%)")
    print(f"R²: {r2['r2']:.4f}")
    print(f"Direction Accuracy: {r2['direction_acc']:.2%}")
    print(f"SuperTrend AI Total Importance: {r2['total_target_importance']:.4f}")
    
    print(f"\nTop 5 SuperTrend AI Features:")
    st_top = sorted(r2['target_importance'].items(), key=lambda x: x[1], reverse=True)[:5]
    for feat, imp in st_top:
        print(f"  {feat}: {imp:.4f}")
    
    # Delta
    print(f"\n{'=' * 80}")
    print(f"DELTA: SuperTrend AI - Moving Averages ({symbol})")
    print(f"{'=' * 80}")
    print(f"RMSE: {r1['rmse']:.4f} → {r2['rmse']:.4f} ({r2['rmse'] - r1['rmse']:+.4f}, {((r2['rmse'] - r1['rmse']) / r1['rmse'] * 100):+.2f}%)")
    print(f"MAE: {r1['mae']:.4f} → {r2['mae']:.4f} ({r2['mae'] - r1['mae']:+.4f}, {((r2['mae'] - r1['mae']) / r1['mae'] * 100):+.2f}%)")
    print(f"R²: {r1['r2']:.4f} → {r2['r2']:.4f} ({r2['r2'] - r1['r2']:+.4f})")
    print(f"Direction Acc: {r1['direction_acc']:.2%} → {r2['direction_acc']:.2%} ({r2['direction_acc'] - r1['direction_acc']:+.2%})")
    print(f"Feature Importance: {r1['total_target_importance']:.4f} → {r2['total_target_importance']:.4f} ({r2['total_target_importance'] - r1['total_target_importance']:+.4f})")
    
    # Verdict
    rmse_improved = r2['rmse'] < r1['rmse']
    mae_improved = r2['mae'] < r1['mae']
    r2_improved = r2['r2'] > r1['r2']
    dir_improved = r2['direction_acc'] > r1['direction_acc']
    importance_improved = r2['total_target_importance'] > r1['total_target_importance']
    
    improvements = sum([rmse_improved, mae_improved, r2_improved, dir_improved, importance_improved])
    
    print(f"\nVERDICT ({symbol}):")
    if improvements >= 4:
        print("  ✅ SuperTrend AI SIGNIFICANTLY IMPROVES performance")
    elif improvements == 3:
        print("  ✅ SuperTrend AI IMPROVES performance")
    elif improvements == 2:
        print("  ➖ SuperTrend AI shows MIXED results")
    else:
        print("  ❌ Traditional MAs perform BETTER")


def main():
    """Run A/B test on multiple datasets."""
    datasets = [
        ('CRWD_daily.csv', 'CRWD'),
        ('NASDAQ_CLSK, 1D_1b5fb.csv', 'CLSK'),
    ]
    
    all_results = []
    
    for csv_file, symbol in datasets:
        csv_path = Path(csv_file)
        if not csv_path.exists():
            print(f"\n⚠️  Skipping {symbol}: {csv_file} not found")
            continue
        
        try:
            result = run_comparison(str(csv_path), symbol)
            all_results.append(result)
            display_results(result)
        except Exception as e:
            print(f"\n❌ Error processing {symbol}: {e}")
            import traceback
            traceback.print_exc()
    
    # Overall summary
    if all_results:
        print(f"\n{'=' * 80}")
        print(f"OVERALL SUMMARY")
        print(f"{'=' * 80}")
        
        rmse_wins = sum(1 for r in all_results if r['supertrend_ai']['rmse'] < r['ma']['rmse'])
        mae_wins = sum(1 for r in all_results if r['supertrend_ai']['mae'] < r['ma']['mae'])
        r2_wins = sum(1 for r in all_results if r['supertrend_ai']['r2'] > r['ma']['r2'])
        dir_wins = sum(1 for r in all_results if r['supertrend_ai']['direction_acc'] > r['ma']['direction_acc'])
        imp_wins = sum(1 for r in all_results if r['supertrend_ai']['total_target_importance'] > r['ma']['total_target_importance'])
        
        total = len(all_results)
        
        print(f"\nSuperTrend AI wins vs Traditional MAs:")
        print(f"  RMSE: {rmse_wins}/{total} datasets")
        print(f"  MAE: {mae_wins}/{total} datasets")
        print(f"  R²: {r2_wins}/{total} datasets")
        print(f"  Direction Accuracy: {dir_wins}/{total} datasets")
        print(f"  Feature Importance: {imp_wins}/{total} datasets")
        
        total_wins = rmse_wins + mae_wins + r2_wins + dir_wins + imp_wins
        total_possible = total * 5
        
        print(f"\nOverall Score: {total_wins}/{total_possible} ({total_wins/total_possible*100:.1f}%)")
        
        print(f"\n{'=' * 80}")
        print(f"FINAL RECOMMENDATION")
        print(f"{'=' * 80}")
        
        if total_wins >= total_possible * 0.6:
            print("✅ ADOPT SuperTrend AI: Replace MAs with SuperTrend AI features")
            print("   SuperTrend AI shows consistent improvements across metrics")
        elif total_wins >= total_possible * 0.4:
            print("➖ MIXED RESULTS: Consider hybrid approach")
            print("   Use both SuperTrend AI and select MAs for complementary signals")
        else:
            print("❌ KEEP Traditional MAs: They perform better overall")
            print("   SuperTrend AI may need parameter tuning or more data")


if __name__ == '__main__':
    main()
