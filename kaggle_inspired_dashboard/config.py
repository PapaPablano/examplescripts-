#!/usr/bin/env python3
"""
Configuration management for Kaggle-inspired dashboard.
Centralized YAML-based configuration loader.
"""

import yaml
import os
from pathlib import Path

# Get the project root directory
PROJECT_ROOT = Path(__file__).parent.parent
CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"


class DotDict:
    """Dictionary wrapper that allows dot notation access."""

    def __init__(self, data):
        self._data = data
        # Convert nested dicts to DotDict
        for key, value in data.items():
            if isinstance(value, dict):
                self._data[key] = DotDict(value)

    def __getattr__(self, key):
        if key.startswith("_"):
            return object.__getattribute__(self, key)
        try:
            return self._data[key]
        except KeyError:
            raise AttributeError(f"Config has no attribute '{key}'")

    def __getitem__(self, key):
        return self._data[key]

    def get(self, key, default=None):
        return self._data.get(key, default)

    def keys(self):
        """Return dictionary keys."""
        return self._data.keys()

    def values(self):
        """Return dictionary values."""
        return self._data.values()

    def items(self):
        """Return dictionary items."""
        return self._data.items()

    def __repr__(self):
        return f"DotDict({self._data})"


def load_config():
    """Load configuration from YAML file."""
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Configuration file not found: {CONFIG_PATH}")

    with open(CONFIG_PATH, "r") as f:
        config_data = yaml.safe_load(f)

    return DotDict(config_data)


# Load config on module import
config = load_config()


# Convenience accessors for common config values
def get_data_config():
    """Get data provider configuration."""
    return config.get("data", {})


def get_model_config():
    """Get model configuration."""
    return config.get("models", {})


def get_dashboard_config():
    """Get dashboard configuration."""
    return config.get("dashboard", {})


def get_api_config():
    """Get API configuration."""
    return config.get("api", {})


# Example usage:
# from kaggle_inspired_dashboard.config import config
# primary_provider = config['data']['primary_provider']
