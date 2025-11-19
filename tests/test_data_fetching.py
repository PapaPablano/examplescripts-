"""Tests for historical data fetching with caching and adequacy checks."""

from datetime import datetime, timedelta

import pandas as pd
import pytest

from option_analysis.cache import InMemoryCacheBackend
from option_analysis.data_fetching import HistoricalDataFetcher
from option_analysis.data_providers import StaticDataProvider


def _make_frame(days: int = 400) -> pd.DataFrame:
    timestamps = pd.date_range(datetime(2023, 1, 1), periods=days, freq="1D")
    return pd.DataFrame(
        {
            "timestamp": timestamps,
            "open": range(days),
            "high": range(days),
            "low": range(days),
            "close": range(days),
            "volume": [1000] * days,
        }
    )


def test_fetcher_uses_cache_when_available():
    provider = StaticDataProvider(frame=_make_frame())
    cache = InMemoryCacheBackend()
    fetcher = HistoricalDataFetcher(provider=provider, cache=cache)

    start = datetime(2023, 1, 1)
    end = datetime(2024, 12, 31)

    frame = fetcher.fetch("SPY", start, end)
    assert not frame.empty

    # Provider data will be mutated to detect caching
    provider.frame.loc[:, "close"] = 0
    cached = fetcher.fetch("SPY", start, end)
    assert cached["close"].iloc[-1] != 0


def test_fetcher_enforces_adequacy_requirements():
    provider = StaticDataProvider(frame=_make_frame(days=100))
    fetcher = HistoricalDataFetcher(
        provider=provider,
        cache=InMemoryCacheBackend(),
        min_rows=150,
        min_span_days=180,
    )

    with pytest.raises(ValueError, match="insufficient rows"):
        fetcher.fetch("AAPL", datetime(2023, 1, 1), datetime(2023, 12, 31))


def test_fetcher_rejects_missing_columns():
    frame = _make_frame()
    frame = frame.drop(columns=["volume"])
    provider = StaticDataProvider(frame=frame)
    fetcher = HistoricalDataFetcher(provider=provider, cache=InMemoryCacheBackend())

    with pytest.raises(ValueError, match="missing columns"):
        fetcher.fetch("MSFT", datetime(2023, 1, 1), datetime(2024, 12, 31))
