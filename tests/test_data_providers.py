"""Tests for market data provider implementations."""

from datetime import datetime

import pytest
import requests

import option_analysis.data_providers as providers
from option_analysis.data_providers import AlphaVantageProvider


class _TimeoutSession:
    def __init__(self):
        self.calls = 0

    def get(self, *args, **kwargs):  # pragma: no cover - simple helper
        self.calls += 1
        raise requests.exceptions.ReadTimeout("Read timed out")


def test_alpha_vantage_provider_retries_on_timeout(monkeypatch):
    monkeypatch.setattr(providers.time, "sleep", lambda *_args, **_kwargs: None)

    session = _TimeoutSession()
    provider = AlphaVantageProvider(
        api_key="dummy",
        session=session,
        timeout=0.1,
        max_retries=1,
        retry_backoff=0,
    )

    start = datetime(2024, 1, 1)
    end = datetime(2024, 1, 5)

    with pytest.raises(RuntimeError, match="Read timed out"):
        provider.fetch("IBM", start=start, end=end, interval="1d")

    assert session.calls == 2
