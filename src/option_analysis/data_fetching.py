"""Historical data fetching with caching, diagnostics, and adequacy checks."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, Optional

import pandas as pd

from .cache import CacheBackend
from .data_providers import MarketDataProvider


@dataclass(slots=True)
class DataAdequacyResult:
    """Outcome of adequacy checks applied to fetched data."""

    sufficient: bool
    issues: list[str]

    def raise_if_insufficient(self) -> None:
        if not self.sufficient:
            problems = "; ".join(self.issues) or "Data adequacy checks failed"
            raise ValueError(problems)


@dataclass(slots=True)
class HistoricalDataFetcher:
    """Fetch historical market data with caching, adequacy checks, and fallbacks."""

    provider: MarketDataProvider
    cache: CacheBackend
    min_rows: int = 252
    min_span_days: int = 365
    required_columns: Iterable[str] = (
        "timestamp",
        "open",
        "high",
        "low",
        "close",
        "volume",
    )
    cache_ttl_seconds: Optional[int] = 60 * 60

    def fetch(self, symbol: str, start: datetime, end: datetime, interval: str = "1d") -> pd.DataFrame:
        cache_key = self._build_cache_key(symbol, start, end, interval)
        cached = self.cache.load(cache_key)
        if cached is not None:
            adequacy = self._check_adequacy(cached)
            if adequacy.sufficient:
                return cached

        frame = self.provider.fetch(symbol, start, end, interval)
        frame = self._normalize(frame)
        adequacy = self._check_adequacy(frame)
        adequacy.raise_if_insufficient()

        self.cache.store(cache_key, frame, ttl_seconds=self.cache_ttl_seconds)
        return frame

    def _build_cache_key(self, symbol: str, start: datetime, end: datetime, interval: str) -> str:
        return f"{symbol}_{start.date()}_{end.date()}_{interval}"

    def _normalize(self, frame: pd.DataFrame) -> pd.DataFrame:
        if frame.empty:
            return frame
        columns = {col.lower(): col for col in frame.columns}
        expected = {col: columns.get(col, col) for col in self.required_columns}
        normalized = frame.rename(columns={v: k for k, v in expected.items() if v in frame.columns})
        normalized["timestamp"] = pd.to_datetime(normalized["timestamp"], errors="coerce")
        normalized = normalized.dropna(subset=["timestamp"])
        normalized = normalized.sort_values("timestamp").reset_index(drop=True)
        return normalized

    def _check_adequacy(self, frame: pd.DataFrame) -> DataAdequacyResult:
        issues: list[str] = []
        if frame.empty:
            issues.append("dataset is empty")
        else:
            missing = [col for col in self.required_columns if col not in frame]
            if missing:
                issues.append(f"missing columns: {missing}")
            if len(frame) < self.min_rows:
                issues.append(f"insufficient rows: {len(frame)} < {self.min_rows}")
            if "timestamp" in frame:
                span = (frame["timestamp"].max() - frame["timestamp"].min()).days
                if span < self.min_span_days:
                    issues.append(f"span too short: {span}d < {self.min_span_days}d")
        return DataAdequacyResult(sufficient=not issues, issues=issues)
