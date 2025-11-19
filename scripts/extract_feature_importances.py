#!/usr/bin/env python3
"""
Extract and analyze feature importances from Advanced ensemble.
Identifies the most predictive features for selective ensemble.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import json

def extract_feature_importances(data_file: str, top_n: int = 40):
    """
    Train Advanced ensemble and extract top N most important features.

    Args:
        data_file: Path to data CSV
        top_n: Number of top features to select

    Returns:
        List of top feature names
    """

    print("="*80)
    print("FEATURE IMPORTANCE ANALYSIS")
    print("="*80)
    print()

    # Load data
    print(f"Loading data: {data_file}")
    data = pd.read_csv(data_file)
    
    if 'timestamp' in data.columns:
        data['timestamp'] = pd.to_datetime(data['timestamp'])
        data = data.set_index('timestamp')

    # Generate all features first
    print("Generating complete feature set...")
    from main_production_system.core.advanced_directional_features import AdvancedDirectionalFeatures
    
    feature_engine = AdvancedDirectionalFeatures()
    kdj_features = feature_engine.create_multi_timeframe_kdj_indicators(data)
    data_with_kdj = pd.concat([data, kdj_features], axis=1)
    consensus_features = feature_engine.create_multi_timeframe_kdj_consensus_features(data_with_kdj)
    data_with_consensus = pd.concat([data_with_kdj, consensus_features], axis=1)
    advanced_features = feature_engine.create_advanced_directional_features(data_with_consensus)
    full_data = pd.concat([data_with_consensus, advanced_features], axis=1)
    
    print(f"Generated {len(full_data.columns)} total features")

    # Train advanced ensemble on full dataset
    print("Training Advanced ensemble...")
    from multi_timeframe_ensemble_advanced import MultiTimeframeAdvancedEnsemble

    ensemble = MultiTimeframeAdvancedEnsemble(timeframes=[5, 20, 50, 200])

    # Prepare target
    if 'target' not in full_data.columns:
        full_data['target'] = full_data['close'].pct_change().shift(-1)

    full_data = full_data.dropna(subset=['target'])

    # Train
    ensemble.train(full_data, target_col='target')

    # Extract importances from each timeframe
    print("\nExtracting feature importances...")
    all_importances = {}

    for tf, model in ensemble.models.items():
        if hasattr(model.model, 'feature_importances_'):
            importances = model.model.feature_importances_
            feature_names = model.feature_columns

            print(f"\nTimeframe {tf}:")
            print(f"  Feature names length: {len(feature_names)}")
            print(f"  Importances length: {len(importances)}")
            print(f"  Feature names: {feature_names[:5]}...")
            print(f"  Importances: {importances[:5]}...")

            # Ensure arrays have same length
            min_len = min(len(feature_names), len(importances))
            feature_names = feature_names[:min_len]
            importances = importances[:min_len]

            importance_df = pd.DataFrame({
                'feature': feature_names,
                'importance': importances
            }).sort_values('importance', ascending=False)

            all_importances[tf] = importance_df

            print(f"\nTimeframe {tf} - Top 10 Features:")
            print(importance_df.head(10).to_string(index=False))

    # Aggregate importances across timeframes
    print("\n" + "="*80)
    print("AGGREGATED FEATURE IMPORTANCES")
    print("="*80)

    # Combine all features
    all_features = {}
    for tf, importance_df in all_importances.items():
        for _, row in importance_df.iterrows():
            feature = row['feature']
            importance = row['importance']

            if feature not in all_features:
                all_features[feature] = []
            all_features[feature].append(importance)

    # Calculate mean importance
    feature_importance_summary = []
    for feature, importances in all_features.items():
        mean_importance = np.mean(importances)
        max_importance = np.max(importances)
        count = len(importances)

        feature_importance_summary.append({
            'feature': feature,
            'mean_importance': mean_importance,
            'max_importance': max_importance,
            'appears_in_n_timeframes': count
        })

    # Sort by mean importance
    feature_df = pd.DataFrame(feature_importance_summary).sort_values(
        'mean_importance', ascending=False
    )

    print(f"\nTop {top_n} Features (aggregated across all timeframes):")
    print(feature_df.head(top_n).to_string(index=False))

    # Select top features
    top_features = feature_df.head(top_n)['feature'].tolist()

    # Save to file
    output_file = 'selected_features.json'
    with open(output_file, 'w') as f:
        json.dump({
            'top_features': top_features,
            'feature_importance_summary': feature_df.to_dict('records')
        }, f, indent=2)

    print(f"\n✅ Saved top {top_n} features to: {output_file}")

    # Feature categories analysis
    print("\n" + "="*80)
    print("FEATURE CATEGORY BREAKDOWN")
    print("="*80)

    categories = {
        'KDJ': [f for f in top_features if 'kdj' in f.lower()],
        'Volume': [f for f in top_features if 'volume' in f.lower() or 'vol' in f.lower()],
        'Divergence': [f for f in top_features if 'divergence' in f.lower() or 'div' in f.lower()],
        'Pattern': [f for f in top_features if 'pattern' in f.lower() or 'engulf' in f.lower()],
        'MACD': [f for f in top_features if 'macd' in f.lower()],
        'Bollinger': [f for f in top_features if 'bb' in f.lower() or 'bollinger' in f.lower()],
        'Regime': [f for f in top_features if 'regime' in f.lower()],
        'Other': []
    }

    # Classify
    for feature in top_features:
        classified = False
        for category in ['KDJ', 'Volume', 'Divergence', 'Pattern', 'MACD', 'Bollinger', 'Regime']:
            if feature in categories[category]:
                classified = True
                break
        if not classified:
            categories['Other'].append(feature)

    print()
    for category, features in categories.items():
        if features:
            print(f"{category}: {len(features)} features")
            for f in features[:5]:  # Show first 5
                print(f"  - {f}")
            if len(features) > 5:
                print(f"  ... and {len(features) - 5} more")

    return top_features


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python extract_feature_importances.py <data_file> [top_n]")
        print()
        print("Example:")
        print("  python extract_feature_importances.py data_NASDAQ_CRWD_2y_1h.csv 40")
        sys.exit(1)

    data_file = sys.argv[1]
    top_n = int(sys.argv[2]) if len(sys.argv) > 2 else 40

    top_features = extract_feature_importances(data_file, top_n)

    print("\n" + "="*80)
    print("NEXT STEPS")
    print("="*80)
    print()
    print("1. Review selected_features.json")
    print("2. Create selective ensemble with these features")
    print("3. Re-run walk-forward validation")
    print("4. Expected: 52-54% accuracy")
    print()
    print("="*80)
