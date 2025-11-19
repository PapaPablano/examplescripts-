from __future__ import annotations

import pandas as pd

from tests.utils import load_data
from core.wave_detection.ultimate_feature_engineer import UltimateFeatureEngineer


def test_single_symbol_features():
    # Load data for ONE symbol, ONE timeframe (e.g., SPY 1h)
    df = load_data('SPY', '1h', days=30)  # Small dataset

    engineer = UltimateFeatureEngineer()
    df_features = engineer.engineer_features(df)

    # Validate
    assert len(df_features.columns) == 39, "Should have 39 features"
    assert 'st_trend_dir' in df_features.columns
    assert 'st_best_multiplier' in df_features.columns
    assert df_features['st_atr'].notna().sum() > 0

    # Check for NaN handling
    print(f"NaN counts:\n{df_features.isna().sum()}")
    print(f"Feature sample:\n{df_features.tail()}")


