"""Caching utilities for market data and intermediate artifacts."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional, Protocol

import pandas as pd


class CacheBackend(Protocol):
    """Protocol for cache implementations."""

    def load(self, key: str) -> Optional[pd.DataFrame]:
        ...

    def store(self, key: str, frame: pd.DataFrame, ttl_seconds: Optional[int] = None) -> None:
        ...

    def invalidate(self, key: str) -> None:
        ...


@dataclass(slots=True)
class FileCacheBackend:
    """Persist cached data frames as parquet files with optional metadata."""

    cache_dir: Path

    def __post_init__(self) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _key_to_path(self, key: str) -> Path:
        safe_key = key.replace("/", "_")
        return self.cache_dir / f"{safe_key}.parquet"

    def _meta_path(self, key: str) -> Path:
        return self._key_to_path(key).with_suffix(".json")

    def load(self, key: str) -> Optional[pd.DataFrame]:
        path = self._key_to_path(key)
        if not path.exists():
            return None
        meta_path = self._meta_path(key)
        if meta_path.exists():
            metadata = json.loads(meta_path.read_text())
            expires_at = metadata.get("expires_at")
            if expires_at is not None and expires_at < time.time():
                self.invalidate(key)
                return None
        return pd.read_parquet(path)

    def store(self, key: str, frame: pd.DataFrame, ttl_seconds: Optional[int] = None) -> None:
        path = self._key_to_path(key)
        frame.to_parquet(path, index=False)
        meta_path = self._meta_path(key)
        if ttl_seconds is not None:
            expires_at = time.time() + ttl_seconds
            meta_path.write_text(json.dumps({"expires_at": expires_at}))
        elif meta_path.exists():
            meta_path.unlink()

    def invalidate(self, key: str) -> None:
        path = self._key_to_path(key)
        meta_path = self._meta_path(key)
        if path.exists():
            path.unlink()
        if meta_path.exists():
            meta_path.unlink()


class InMemoryCacheBackend:
    """Simple in-memory cache for testing."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[pd.DataFrame, Optional[float]]] = {}

    def load(self, key: str) -> Optional[pd.DataFrame]:
        record = self._store.get(key)
        if record is None:
            return None
        frame, expires_at = record
        if expires_at is not None and expires_at < time.time():
            self.invalidate(key)
            return None
        return frame.copy()

    def store(self, key: str, frame: pd.DataFrame, ttl_seconds: Optional[int] = None) -> None:
        expires_at = time.time() + ttl_seconds if ttl_seconds is not None else None
        self._store[key] = (frame.copy(), expires_at)

    def invalidate(self, key: str) -> None:
        self._store.pop(key, None)
