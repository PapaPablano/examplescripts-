#!/usr/bin/env python3
"""
Train Multi-Timeframe System

Main script to train the complete multi-timeframe ensemble system
integrated with regime-specific models.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import logging
import sys
from datetime import datetime

# Import your existing modules
import sys
from pathlib import Path

# Add the main production system to path
sys.path.insert(0, str(Path(__file__).parent / "main_production_system" / "core"))

from advanced_directional_features import AdvancedDirectionalFeatures
from multi_timeframe_ensemble import MultiTimeframeEnsemble

# Try to import regime_specific_ensemble if it exists
try:
    from regime_specific_ensemble import RegimeSpecificEnsemble
except ImportError:
    RegimeSpecificEnsemble = None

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


def create_enhanced_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create multi-timeframe features."""
    logger.info("Creating enhanced multi-timeframe features...")

    feature_engine = AdvancedDirectionalFeatures()

    # Create multi-timeframe indicators
    mtf_features = feature_engine.create_multi_timeframe_indicators(df)
    logger.info(f"Created {len(mtf_features.columns)} multi-timeframe indicators")

    # Create consensus features
    combined_df = pd.concat([df, mtf_features], axis=1)
    consensus_features = feature_engine.create_timeframe_consensus_features(combined_df)
    logger.info(f"Created {len(consensus_features.columns)} consensus features")

    # Create existing advanced features
    advanced_features = feature_engine.create_advanced_directional_features(df)
    logger.info(f"Created {len(advanced_features.columns)} advanced features")

    # Combine all features
    all_features = pd.concat([df, mtf_features, consensus_features, advanced_features], axis=1)

    # Remove duplicates
    all_features = all_features.loc[:, ~all_features.columns.duplicated()]

    logger.info(f"Total features: {len(all_features.columns)}")
    return all_features


def train_multi_timeframe_system(
    data_file: str,
    target_col: str = 'target',
    timeframes: list = [5, 20, 50, 200],
    output_dir: str = "models/mtfe_system",
    use_regime_specific: bool = True
):
    """
    Train the complete multi-timeframe system.

    Args:
        data_file: Path to engineered data CSV
        target_col: Name of target column
        timeframes: List of timeframes to use
        output_dir: Directory to save models
        use_regime_specific: Train separate models per regime
    """

    print("=" * 80)
    print("MULTI-TIMEFRAME ENSEMBLE TRAINING")
    print("=" * 80)
    print(f"Data file: {data_file}")
    print(f"Timeframes: {timeframes}")
    print(f"Regime-specific: {use_regime_specific}")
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

    # Create enhanced features
    df_enhanced = create_enhanced_features(df)

    # Train models
    if use_regime_specific and RegimeSpecificEnsemble is not None:
        logger.info("Training regime-specific multi-timeframe models...")

        # Create regime-specific ensemble with multi-timeframe capability
        ensemble = RegimeSpecificEnsemble(
            model_dir=output_dir
        )

        # Train standard regime models
        try:
            metrics = ensemble.train_ensemble(df_enhanced, target_col)

            print("\n" + "=" * 80)
            print("TRAINING RESULTS BY REGIME")
            print("=" * 80)
            for regime, metric in metrics.items():
                print(f"\n{regime} Regime:")
                print(f"  Samples: {metric['samples']}")
                print(f"  MAE: {metric['mae']:.4f}")
                print(f"  RMSE: {metric['rmse']:.4f}")
                print(f"  Directional Accuracy: {metric['directional_accuracy']:.2f}%")
        except AttributeError:
            logger.warning("RegimeSpecificEnsemble doesn't have train_ensemble method. Using basic ensemble.")
            use_regime_specific = False
    else:
        use_regime_specific = False

    else:
        logger.info("Training single multi-timeframe ensemble...")

        ensemble = MultiTimeframeEnsemble(
            timeframes=timeframes,
            model_dir=output_dir
        )

        ensemble.train(df_enhanced, target_col)

        print("\n" + "=" * 80)
        print("TRAINING COMPLETE")
        print("=" * 80)
        print(f"Models saved to: {output_dir}")

    # Test predictions on latest data
    logger.info("\nTesting predictions on latest data...")
    latest_data = df_enhanced.tail(100)

    if use_regime_specific:
        predictions = ensemble.predict(latest_data)
        print(f"\nSample predictions (last 5): {predictions[-5:]}")
    else:
        prediction = ensemble.predict(latest_data, regime='MEDIUM', return_details=True)
        print(f"\nEnsemble prediction: {prediction['ensemble_prediction']:.4f}")
        print(f"Individual predictions: {prediction['individual_predictions']}")
        print(f"Weights: {prediction['weights']}")
        print(f"Consensus (std): {prediction['timeframe_consensus']:.4f}")

    print("\n" + "=" * 80)
    print("TRAINING SESSION COMPLETE")
    print("=" * 80)

    return ensemble


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python train_multi_timeframe_system.py <data_file> [output_dir]")
        print()
        print("Example:")
        print("  python train_multi_timeframe_system.py CRWD_engineered.csv models/mtfe")
        sys.exit(1)

    data_file = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else "models/mtfe_system"

    # Train the system
    ensemble = train_multi_timeframe_system(
        data_file=data_file,
        output_dir=output_dir,
        use_regime_specific=True  # Set to False to train without regimes
    )

    print(f"\n✅ Models saved to: {output_dir}")
    print("\nNext steps:")
    print("  1. Run walk-forward validation")
    print("  2. Compare performance vs baseline")
    print("  3. Deploy to shadow mode")
