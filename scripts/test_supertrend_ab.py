"""A/B Test: Baseline (31 features) vs SuperTrend AI Enhanced (36 features)."""

from __future__ import annotations

import sys
from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from option_analysis.data_leakage_prevention import DataLeakagePrevention


def calculate_directional_accuracy(y_true, y_pred):
    """Calculate percentage of correct directional predictions."""
    true_direction = np.diff(y_true) > 0
    pred_direction = np.diff(y_pred) > 0
    return np.mean(true_direction == pred_direction) * 100


def calculate_mape(y_true, y_pred):
    """Calculate Mean Absolute Percentage Error."""
    return np.mean(np.abs((y_true - y_pred) / y_true)) * 100


def run_xgboost_test(features, target, test_size=0.2, random_state=42):
    """Train XGBoost and return metrics."""
    from xgboost import XGBRegressor
    
    # Drop NaN rows
    valid_idx = ~(features.isna().any(axis=1) | target.isna())
    X = features[valid_idx]
    y = target[valid_idx]
    
    # Train/test split
    split_idx = int(len(X) * (1 - test_size))
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]
    
    # Train model
    model = XGBRegressor(
        n_estimators=100,
        max_depth=4,
        learning_rate=0.1,
        subsample=0.8,
        random_state=random_state,
    )
    model.fit(X_train, y_train)
    
    # Predictions
    y_pred = model.predict(X_test)
    
    # Calculate metrics
    mae = mean_absolute_error(y_test, y_pred)
    rmse = np.sqrt(mean_squared_error(y_test, y_pred))
    r2 = r2_score(y_test, y_pred)
    mape = calculate_mape(y_test.values, y_pred)
    dir_acc = calculate_directional_accuracy(y_test.values, y_pred)
    
    # Feature importance (top 10)
    importance = pd.DataFrame({
        'feature': X.columns,
        'importance': model.feature_importances_
    }).sort_values('importance', ascending=False).head(10)
    
    return {
        'mae': mae,
        'rmse': rmse,
        'r2': r2,
        'mape': mape,
        'dir_acc': dir_acc,
        'test_size': len(y_test),
        'importance': importance,
    }


def test_baseline(df, dlp, timeframe='daily'):
    """Test baseline: features WITHOUT SuperTrend AI."""
    features = dlp.create_forward_only_features(
        df,
        price_col='close',
        volume_col='volume',
        lags=(1, 2, 5, 10),
        returns_windows=(1, 5, 10),
        rolling_windows=(5, 10, 20),
        enable_supertrend=False,  # Explicitly disable
        timeframe=timeframe,
    )
    
    # Get feature columns and exclude SuperTrend AI features
    # Only select columns that start with 'close_' (engineered features)
    all_cols = features.columns.tolist()
    engineered_cols = [col for col in all_cols if col.startswith('close_')]
    
    supertrend_base_names = ['supertrend', 'trend_flag', 'perf_ama', 'supertrend_factor', 'perf_index']
    supertrend_cols = [f'close_{name}' for name in supertrend_base_names if f'close_{name}' in engineered_cols]
    
    # Exclude SuperTrend features for baseline
    baseline_cols = [col for col in engineered_cols if col not in supertrend_cols]
    
    return features[baseline_cols], df['target']


def test_enhanced(df, dlp, timeframe='4h'):
    """Test enhanced: features WITH SuperTrend AI."""
    features = dlp.create_forward_only_features(
        df,
        price_col='close',
        volume_col='volume',
        lags=(1, 2, 5, 10),
        returns_windows=(1, 5, 10),
        rolling_windows=(5, 10, 20),
        enable_supertrend=True,  # Explicitly enable
        timeframe=timeframe,
    )
    
    # Get feature columns - only engineered features starting with 'close_'
    all_cols = features.columns.tolist()
    engineered_cols = [col for col in all_cols if col.startswith('close_')]
    
    return features[engineered_cols], df['target']


def run_ab_test():
    """Run A/B test on both datasets."""
    datasets = {
        'CRWD_240m': '/Users/ericpeterson/ml_analysis_platform/NASDAQ_CRWD, 240_b046e.csv',
        'CLSK_240m': '/Users/ericpeterson/ml_analysis_platform/NASDAQ_CLSK, 240_93e30.csv',
    }
    
    results = {}
    
    for symbol, csv_path in datasets.items():
        if not Path(csv_path).exists():
            print(f"⚠️  {csv_path} not found, skipping {symbol}")
            continue
        
        print(f"\n{'=' * 80}")
        print(f"TESTING {symbol}")
        print(f"{'=' * 80}")
        
        # Load data
        df = pd.read_csv(csv_path)
        
        # Normalize column names to lowercase
        df.columns = df.columns.str.lower()
        
        # Handle different timestamp column names
        if 'time' in df.columns:
            df = df.rename(columns={'time': 'timestamp'})
        
        # Convert timestamp (handle Unix timestamps)
        if df['timestamp'].dtype in ['int64', 'float64']:
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='s')
        else:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
        df['target'] = df['close'].shift(-1).ffill()
        
        dlp = DataLeakagePrevention(timestamp_col='timestamp', target_col='target')
        
        # Determine timeframe from symbol name
        if '240' in csv_path or '4h' in symbol.lower():
            timeframe = '4h'
        else:
            timeframe = 'daily'
        
        # Baseline test
        print(f"\n📊 Baseline (no SuperTrend AI, timeframe={timeframe})...")
        baseline_X, baseline_y = test_baseline(df, dlp, timeframe=timeframe)
        baseline_metrics = run_xgboost_test(baseline_X, baseline_y, random_state=42)
        
        print(f"   Features: {len(baseline_X.columns)}")
        print(f"   MAE: {baseline_metrics['mae']:.2f} ({baseline_metrics['mape']:.2f}% MAPE)")
        print(f"   RMSE: {baseline_metrics['rmse']:.2f}")
        print(f"   R²: {baseline_metrics['r2']:.4f}")
        print(f"   Directional Accuracy: {baseline_metrics['dir_acc']:.1f}%")
        
        # Enhanced test
        print(f"\n📊 Enhanced (with SuperTrend AI, timeframe={timeframe})...")
        enhanced_X, enhanced_y = test_enhanced(df, dlp, timeframe=timeframe)
        enhanced_metrics = run_xgboost_test(enhanced_X, enhanced_y, random_state=42)
        
        print(f"   Features: {len(enhanced_X.columns)}")
        print(f"   MAE: {enhanced_metrics['mae']:.2f} ({enhanced_metrics['mape']:.2f}% MAPE)")
        print(f"   RMSE: {enhanced_metrics['rmse']:.2f}")
        print(f"   R²: {enhanced_metrics['r2']:.4f}")
        print(f"   Directional Accuracy: {enhanced_metrics['dir_acc']:.1f}%")
        
        # Calculate improvements
        mae_improve = ((baseline_metrics['mae'] - enhanced_metrics['mae']) / baseline_metrics['mae']) * 100
        rmse_improve = ((baseline_metrics['rmse'] - enhanced_metrics['rmse']) / baseline_metrics['rmse']) * 100
        r2_improve = enhanced_metrics['r2'] - baseline_metrics['r2']
        dir_improve = enhanced_metrics['dir_acc'] - baseline_metrics['dir_acc']
        
        print(f"\n🎯 SuperTrend AI Impact:")
        print(f"   MAE: {mae_improve:+.1f}% {'✅' if mae_improve > 0 else '❌'}")
        print(f"   RMSE: {rmse_improve:+.1f}% {'✅' if rmse_improve > 0 else '❌'}")
        print(f"   R²: {r2_improve:+.4f} {'✅' if r2_improve > 0 else '❌'}")
        print(f"   Directional Accuracy: {dir_improve:+.1f}% {'✅' if dir_improve > 0 else '❌'}")
        
        # Check for SuperTrend AI in top features
        st_features = [f for f in enhanced_metrics['importance']['feature'] 
                       if any(x in f for x in ['supertrend', 'trend_flag', 'perf_ama', 'perf_index'])]
        
        if st_features:
            print(f"\n🌟 SuperTrend AI features in top 10:")
            for feat in st_features:
                row = enhanced_metrics['importance'][enhanced_metrics['importance']['feature'] == feat]
                if not row.empty:
                    print(f"   {feat}: {row['importance'].values[0]:.4f}")
        else:
            print(f"\n⚠️  No SuperTrend AI features in top 10 most important")
        
        results[symbol] = {
            'baseline': baseline_metrics,
            'enhanced': enhanced_metrics,
            'improvement': {
                'mae_pct': mae_improve,
                'rmse_pct': rmse_improve,
                'r2_diff': r2_improve,
                'dir_diff': dir_improve,
            }
        }
    
    # Overall summary
    print(f"\n{'=' * 80}")
    print("OVERALL A/B TEST SUMMARY")
    print(f"{'=' * 80}")
    
    wins = 0
    total = 0
    metrics = ['mae_pct', 'rmse_pct', 'r2_diff', 'dir_diff']
    
    for symbol, data in results.items():
        print(f"\n{symbol}:")
        improvements = data['improvement']
        
        # Count wins (positive for mae/rmse reduction, positive for r2/dir increase)
        symbol_wins = 0
        if improvements['mae_pct'] > 0:  # Lower MAE is better
            symbol_wins += 1
            total += 1
        else:
            total += 1
            
        if improvements['rmse_pct'] > 0:  # Lower RMSE is better
            symbol_wins += 1
            total += 1
        else:
            total += 1
            
        if improvements['r2_diff'] > 0:  # Higher R² is better
            symbol_wins += 1
            total += 1
        else:
            total += 1
            
        if improvements['dir_diff'] > 0:  # Higher accuracy is better
            symbol_wins += 1
            total += 1
        else:
            total += 1
        
        wins += symbol_wins
        win_rate = (symbol_wins / 4) * 100
        print(f"  Win Rate: {symbol_wins}/4 ({win_rate:.0f}%)")
    
    overall_win_rate = (wins / total) * 100 if total > 0 else 0
    
    print(f"\n{'=' * 80}")
    print(f"FINAL SCORE: {wins}/{total} ({overall_win_rate:.0f}%)")
    print(f"{'=' * 80}")
    
    if overall_win_rate >= 75:
        print("✅ STRONG IMPROVEMENT - SuperTrend AI significantly enhances performance")
    elif overall_win_rate >= 50:
        print("⚠️  MODERATE IMPROVEMENT - SuperTrend AI shows mixed results")
    else:
        print("❌ NO IMPROVEMENT - Baseline performs better")
    
    # Compare to previous baseline
    print(f"\n{'=' * 80}")
    print("COMPARISON TO PREVIOUS BASELINE")
    print(f"{'=' * 80}")
    print("Previous Results (with KDJ):")
    print("  Current MAE: 11.68 (2.58% MAPE)")
    print("  KDJ Improvement: +2.9% MAE, +2.5% directional accuracy")
    print("  Directional Accuracy: 66.7% (CRWD), 50.1% (CLSK)")
    
    if 'CRWD' in results:
        crwd = results['CRWD']['enhanced']
        print(f"\nNew Results (with KDJ + SuperTrend AI):")
        print(f"  CRWD MAE: {crwd['mae']:.2f} ({crwd['mape']:.2f}% MAPE)")
        print(f"  CRWD Directional Accuracy: {crwd['dir_acc']:.1f}%")
        
        # Compare to 11.68 baseline
        mae_vs_orig = ((11.68 - crwd['mae']) / 11.68) * 100
        dir_vs_orig = crwd['dir_acc'] - 66.7
        
        print(f"\nImprovement vs Original Baseline:")
        print(f"  MAE: {mae_vs_orig:+.1f}% {'✅' if mae_vs_orig > 0 else '❌'}")
        print(f"  Directional Accuracy: {dir_vs_orig:+.1f}% {'✅' if dir_vs_orig > 0 else '❌'}")


if __name__ == '__main__':
    run_ab_test()
