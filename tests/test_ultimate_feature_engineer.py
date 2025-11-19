from __future__ import annotations

import pandas as pd
import numpy as np

from core.wave_detection.ultimate_feature_engineer import UltimateFeatureEngineer


def test_ultimate_feature_engineer_feature_count():
    # Generate sample OHLCV data
    n = 300
    dates = pd.date_range("2024-01-01", periods=n, freq="H")
    base = 100 + np.cumsum(np.random.normal(0, 0.2, n))
    df = pd.DataFrame(
        {
            "open": base + np.random.normal(0, 0.1, n),
            "high": base + np.random.normal(0.3, 0.1, n),
            "low": base + np.random.normal(-0.3, 0.1, n),
            "close": base + np.random.normal(0, 0.1, n),
            "volume": np.random.randint(1_000, 5_000, n),
        },
        index=dates,
    )

    eng = UltimateFeatureEngineer()
    feats = eng.create_features(df)

    # Required SuperTrend feature columns
    for col in [
        "st_atr",
        "st_best_multiplier",
        "st_trend_dir",
        "st_band",
        "st_long_entry",
        "st_short_entry",
        "st_price_distance",
        "st_trend_strength",
    ]:
        assert col in feats.columns

    # Expect total of 39 engineered features
    assert len(feats.columns) == 39


