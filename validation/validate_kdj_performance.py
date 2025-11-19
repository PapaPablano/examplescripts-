#!/usr/bin/env python3
"""
Validate Multi-Timeframe KDJ Ensemble Performance

Compares KDJ ensemble predictions against baseline and calculates performance metrics.
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
import warnings
warnings.filterwarnings('ignore')

# Add the main production system to path
sys.path.insert(0, str(Path(__file__).parent / "main_production_system" / "core"))

from advanced_directional_features import AdvancedDirectionalFeatures
from multi_timeframe_ensemble_kdj import MultiTimeframeKDJEnsemble
from sklearn.metrics import mean_absolute_error, mean_squared_error


def calculate_directional_accuracy(predictions, actuals):
    """Calculate directional accuracy."""
    pred_direction = np.sign(predictions)
    actual_direction = np.sign(actuals)
    return np.mean(pred_direction == actual_direction) * 100


def validate_kdj_performance(data_file: str, test_split: float = 0.2):
    """
    Validate KDJ ensemble performance.
    
    Args:
        data_file: Path to data file
        test_split: Fraction of data to use for testing
    """
    
    print("=" * 80)
    print("KDJ ENSEMBLE PERFORMANCE VALIDATION")
    print("=" * 80)
    print()
    
    # Load data
    print(f"Loading data from {data_file}...")
    df = pd.read_csv(data_file)
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df = df.sort_values('timestamp').reset_index(drop=True)
    
    # Create target if needed
    if 'target' not in df.columns:
        df['target'] = df['close'].pct_change().shift(-1)
        df = df.dropna(subset=['target'])
    
    # Create features
    print("Creating KDJ features...")
    feature_engine = AdvancedDirectionalFeatures()
    
    kdj_mtf_features = feature_engine.create_multi_timeframe_kdj_indicators(df)
    combined_df = pd.concat([df, kdj_mtf_features], axis=1)
    kdj_consensus_features = feature_engine.create_multi_timeframe_kdj_consensus_features(combined_df)
    advanced_features = feature_engine.create_advanced_directional_features(df)
    
    all_features = pd.concat([df, kdj_mtf_features, kdj_consensus_features, advanced_features], axis=1)
    all_features = all_features.loc[:, ~all_features.columns.duplicated()]
    
    print(f"Created {len(all_features.columns)} total features")
    
    # Split data
    split_idx = int(len(all_features) * (1 - test_split))
    train_data = all_features.iloc[:split_idx].copy()
    test_data = all_features.iloc[split_idx:].copy()
    
    print(f"\nTrain samples: {len(train_data)}")
    print(f"Test samples: {len(test_data)}")
    
    # Train ensemble
    print("\n" + "-" * 80)
    print("Training KDJ Ensemble...")
    print("-" * 80)
    
    ensemble = MultiTimeframeKDJEnsemble(
        timeframes=[5, 20, 50, 200],
        model_dir="models/mtfe_kdj_val"
    )
    
    ensemble.train(train_data, target_col='target')
    
    # Make predictions
    print("\n" + "-" * 80)
    print("Making Predictions...")
    print("-" * 80)
    
    test_features = test_data.drop(columns=['timestamp', 'target'], errors='ignore')
    
    predictions = []
    actuals = []
    individual_preds = {tf: [] for tf in [5, 20, 50, 200]}
    
    for idx in range(len(test_data)):
        try:
            sample = test_features.iloc[idx:idx+1]
            pred_details = ensemble.predict(sample, regime='MEDIUM', return_details=True)
            
            predictions.append(pred_details['ensemble_prediction'])
            actuals.append(test_data.iloc[idx]['target'])
            
            for tf in [5, 20, 50, 200]:
                individual_preds[tf].append(pred_details['individual_predictions'][tf])
                
        except Exception as e:
            print(f"Prediction error at index {idx}: {e}")
            continue
    
    predictions = np.array(predictions)
    actuals = np.array(actuals)
    
    # Calculate metrics
    print("\n" + "=" * 80)
    print("PERFORMANCE METRICS")
    print("=" * 80)
    
    # Ensemble metrics
    mae_ensemble = mean_absolute_error(actuals, predictions)
    rmse_ensemble = np.sqrt(mean_squared_error(actuals, predictions))
    dir_acc_ensemble = calculate_directional_accuracy(predictions, actuals)
    
    print(f"\nEnsemble Performance:")
    print(f"  MAE: {mae_ensemble:.6f}")
    print(f"  RMSE: {rmse_ensemble:.6f}")
    print(f"  Directional Accuracy: {dir_acc_ensemble:.2f}%")
    
    # Individual timeframe metrics
    print(f"\nIndividual Timeframe Performance:")
    print("-" * 80)
    for tf in [5, 20, 50, 200]:
        tf_preds = np.array(individual_preds[tf])
        if len(tf_preds) > 0:
            mae = mean_absolute_error(actuals, tf_preds)
            rmse = np.sqrt(mean_squared_error(actuals, tf_preds))
            dir_acc = calculate_directional_accuracy(tf_preds, actuals)
            print(f"  TF {tf}:")
            print(f"    MAE: {mae:.6f}")
            print(f"    RMSE: {rmse:.6f}")
            print(f"    Directional Accuracy: {dir_acc:.2f}%")
    
    # Compare to baseline (simple moving average prediction)
    print(f"\n" + "=" * 80)
    print("BASELINE COMPARISON")
    print("=" * 80)
    
    # Simple baseline: predict last return
    baseline_preds = test_data['close'].pct_change().shift(1).fillna(0).values[:len(actuals)]
    baseline_mae = mean_absolute_error(actuals, baseline_preds)
    baseline_rmse = np.sqrt(mean_squared_error(actuals, baseline_preds))
    baseline_dir_acc = calculate_directional_accuracy(baseline_preds, actuals)
    
    print(f"\nBaseline (Simple Return):")
    print(f"  MAE: {baseline_mae:.6f}")
    print(f"  RMSE: {baseline_rmse:.6f}")
    print(f"  Directional Accuracy: {baseline_dir_acc:.2f}%")
    
    print(f"\nKDJ Ensemble vs Baseline:")
    print(f"  MAE Improvement: {((baseline_mae - mae_ensemble) / baseline_mae * 100):.2f}%")
    print(f"  RMSE Improvement: {((baseline_rmse - rmse_ensemble) / baseline_rmse * 100):.2f}%")
    print(f"  Directional Accuracy Improvement: {dir_acc_ensemble - baseline_dir_acc:.2f}%")
    
    print("\n" + "=" * 80)
    print("VALIDATION COMPLETE")
    print("=" * 80)
    
    return {
        'ensemble': {
            'mae': mae_ensemble,
            'rmse': rmse_ensemble,
            'dir_acc': dir_acc_ensemble
        },
        'baseline': {
            'mae': baseline_mae,
            'rmse': baseline_rmse,
            'dir_acc': baseline_dir_acc
        }
    }


if __name__ == "__main__":
    import sys
    
    data_file = sys.argv[1] if len(sys.argv) > 1 else "CRWD_engineered.csv"
    
    results = validate_kdj_performance(data_file, test_split=0.2)
    
    print(f"\n✅ Validation complete!")
    print(f"\nKey Metrics:")
    print(f"  Ensemble Directional Accuracy: {results['ensemble']['dir_acc']:.2f}%")
    print(f"  Baseline Directional Accuracy: {results['baseline']['dir_acc']:.2f}%")
    print(f"  Improvement: {results['ensemble']['dir_acc'] - results['baseline']['dir_acc']:.2f}%")
