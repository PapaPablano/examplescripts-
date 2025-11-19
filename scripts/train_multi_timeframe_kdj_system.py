#!/usr/bin/env python3
"""
Train Multi-Timeframe KDJ System

Main script to train the complete multi-timeframe ensemble system
based on KDJ indicators across multiple timeframes.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import logging
import sys

# Import your existing modules
import sys
from pathlib import Path

# Add the main production system to path
sys.path.insert(0, str(Path(__file__).parent / "main_production_system" / "core"))

from advanced_directional_features import AdvancedDirectionalFeatures
from multi_timeframe_ensemble_kdj import MultiTimeframeKDJEnsemble

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_and_prepare_data(data_file: str) -> pd.DataFrame:
    """Load and prepare training data."""
    logger.info(f"Loading data from {data_file}")

    df = pd.read_csv(data_file)
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df = df.sort_values('timestamp').reset_index(drop=True)

    logger.info(f"Loaded {len(df)} samples")
    return df


def create_kdj_enhanced_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create multi-timeframe KDJ features."""
    logger.info("Creating enhanced multi-timeframe KDJ features...")

    feature_engine = AdvancedDirectionalFeatures()

    # Create multi-timeframe KDJ indicators
    kdj_mtf_features = feature_engine.create_multi_timeframe_kdj_indicators(df)
    logger.info(f"Created {len(kdj_mtf_features.columns)} multi-timeframe KDJ indicators")

    # Create KDJ consensus features
    combined_df = pd.concat([df, kdj_mtf_features], axis=1)
    kdj_consensus_features = feature_engine.create_multi_timeframe_kdj_consensus_features(combined_df)
    logger.info(f"Created {len(kdj_consensus_features.columns)} KDJ consensus features")

    # Create existing advanced features (includes KDJ consensus)
    advanced_features = feature_engine.create_advanced_directional_features(df)
    logger.info(f"Created {len(advanced_features.columns)} advanced features")

    # Combine all features
    all_features = pd.concat([df, kdj_mtf_features, kdj_consensus_features, advanced_features], axis=1)

    # Remove duplicates
    all_features = all_features.loc[:, ~all_features.columns.duplicated()]

    logger.info(f"Total features: {len(all_features.columns)}")
    return all_features


def train_multi_timeframe_kdj_system(
    data_file: str,
    target_col: str = 'target',
    timeframes: list = [5, 20, 50, 200],
    output_dir: str = "models/mtfe_kdj_system",
):
    """
    Train the complete multi-timeframe KDJ system.

    Args:
        data_file: Path to engineered data CSV
        target_col: Name of target column
        timeframes: List of timeframes to use
        output_dir: Directory to save models
    """

    print("=" * 80)
    print("MULTI-TIMEFRAME KDJ ENSEMBLE TRAINING")
    print("=" * 80)
    print(f"Data file: {data_file}")
    print(f"Timeframes: {timeframes}")
    print(f"Output directory: {output_dir}")
    print("=" * 80)
    print()

    # Load data
    df = load_and_prepare_data(data_file)

    # Create target if not exists
    if target_col not in df.columns:
        logger.info(f"Creating target column: {target_col}")
        df[target_col] = df['close'].pct_change().shift(-1)
        df = df.dropna(subset=[target_col])

    # Create enhanced KDJ features
    df_enhanced = create_kdj_enhanced_features(df)

    # Train KDJ ensemble
    logger.info("Training multi-timeframe KDJ ensemble...")

    ensemble = MultiTimeframeKDJEnsemble(
        timeframes=timeframes,
        model_dir=output_dir
    )

    ensemble.train(df_enhanced, target_col)

    print("\n" + "=" * 80)
    print("TRAINING COMPLETE")
    print("=" * 80)
    print(f"Models saved to: {output_dir}")

    # Test predictions on latest data
    logger.info("\nTesting KDJ predictions on latest data...")
    latest_data = df_enhanced.tail(100)

    prediction = ensemble.predict(latest_data, regime='MEDIUM', return_details=True)
    print(f"\nEnsemble prediction: {prediction['ensemble_prediction']:.4f}")
    print(f"Individual predictions:")
    for tf, pred in prediction['individual_predictions'].items():
        print(f"  TF {tf}: {pred:.4f}")
    print(f"Weights: {prediction['weights']}")
    print(f"Consensus (std): {prediction['timeframe_consensus']:.4f}")

    print("\n" + "=" * 80)
    print("KDJ TRAINING SESSION COMPLETE")
    print("=" * 80)

    return ensemble


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python train_multi_timeframe_kdj_system.py <data_file> [output_dir]")
        print()
        print("Example:")
        print("  python train_multi_timeframe_kdj_system.py CRWD_engineered.csv models/mtfe_kdj")
        sys.exit(1)

    data_file = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else "models/mtfe_kdj_system"

    # Train the system
    ensemble = train_multi_timeframe_kdj_system(
        data_file=data_file,
        output_dir=output_dir,
    )

    print(f"\n✅ KDJ models saved to: {output_dir}")
    print("\nNext steps:")
    print("  1. Run walk-forward validation")
    print("  2. Compare performance vs baseline")
    print("  3. Deploy to shadow mode")
