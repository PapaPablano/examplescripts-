"""Placeholder tests for the option analysis platform."""

import pandas as pd
from option_analysis import config


def test_app_config_directories(tmp_path):
    cfg = config.AppConfig(
        data_dir=tmp_path / "data",
        feature_cache_dir=tmp_path / "cache",
        model_dir=tmp_path / "models",
    )
    cfg.ensure_directories()

    assert cfg.data_dir.exists()
    assert cfg.feature_cache_dir.exists()
    assert cfg.model_dir.exists()
