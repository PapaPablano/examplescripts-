from __future__ import annotations

from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd


def load_data(symbol: str, timeframe: Literal['10min','1h','4h','1d'] = '1h', days: int = 30) -> pd.DataFrame:
    """Load OHLCV data for tests. Generates synthetic data for simplicity.

    Args:
        symbol: Ticker symbol (unused in synthetic generator)
        timeframe: Candle timeframe
        days: Number of days to generate

    Returns:
        DataFrame with columns: open, high, low, close, volume
    """
    if timeframe == '10min':
        freq = '10min'
        periods = days * 6 * 24  # 6 per hour
    elif timeframe == '1h':
        freq = '1h'
        periods = days * 24
    elif timeframe == '4h':
        freq = '4h'
        periods = days * 6
    else:
        freq = '1d'
        periods = days

    idx = pd.date_range(end=pd.Timestamp.utcnow(), periods=periods, freq=freq)
    rng = np.random.default_rng(42)
    base = 100 + np.cumsum(rng.normal(0, 0.5, size=periods))

    open_ = base + rng.normal(0, 0.2, size=periods)
    high = base + rng.normal(0.6, 0.2, size=periods)
    low = base + rng.normal(-0.6, 0.2, size=periods)
    close = base + rng.normal(0, 0.2, size=periods)
    volume = rng.integers(100_000, 1_000_000, size=periods)

    df = pd.DataFrame(
        {
            'open': open_,
            'high': high,
            'low': low,
            'close': close,
            'volume': volume,
        },
        index=idx,
    )

    return df


def save_waves_to_csv(waves: list[dict], filepath: str) -> str:
    """Save waves (dict format) to CSV for quick inspection in tests/CLI."""
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not waves:
        pd.DataFrame().to_csv(path, index=False)
        return str(path)

    rows = []
    for w in waves:
        row = {k: v for k, v in w.items() if k != 'features'}
        # Flatten a few key engineered features for quick overview
        feats = w.get('features', {})
        row['eng_st_trend_dir'] = feats.get('eng_st_trend_dir')
        row['eng_st_best_multiplier'] = feats.get('eng_st_best_multiplier')
        rows.append(row)

    pd.DataFrame(rows).to_csv(path, index=False)
    return str(path)


