"""Market data provider abstractions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import os
import time
from typing import Protocol, Optional, Dict, Any, List
import logging

import pandas as pd
import requests

# Polygon.io import (lazy loaded to avoid hard dependency)
try:
    from polygon import RESTClient

    POLYGON_AVAILABLE = True
except ImportError:
    POLYGON_AVAILABLE = False
    RESTClient = None

# Yahoo Finance import (free, no API key required)
try:
    import yfinance as yf

    YFINANCE_AVAILABLE = True
except ImportError:
    YFINANCE_AVAILABLE = False
    yf = None

# Finnhub import (official SDK)
try:
    import finnhub

    FINNHUB_AVAILABLE = True
except ImportError:
    FINNHUB_AVAILABLE = False
    finnhub = None

logger = logging.getLogger(__name__)


class MarketDataProvider(Protocol):
    """Protocol describing a market data source."""

    def fetch(
        self,
        symbol: str,
        start: datetime,
        end: datetime,
        interval: str,
    ) -> pd.DataFrame:
        """Return OHLCV data between start and end inclusive."""


@dataclass(slots=True)
class StaticDataProvider:
    """Simple provider that always returns the same frame (used for testing)."""

    frame: pd.DataFrame

    def fetch(
        self, symbol: str, start: datetime, end: datetime, interval: str
    ) -> pd.DataFrame:
        filtered = self.frame[
            (self.frame["timestamp"] >= start) & (self.frame["timestamp"] <= end)
        ]
        filtered = filtered.sort_values("timestamp").reset_index(drop=True)
        return filtered


@dataclass(slots=True)
class AlphaVantageProvider:
    """Historical price provider backed by the Alpha Vantage HTTP API.

    Uses foolproof AlphaVantageClient internally for robust response handling,
    automatic rate limiting, month-based pagination, and comprehensive error handling.
    """

    api_key: str | None = None
    timezone: str = "US/Eastern"
    session: Optional[requests.Session] = None
    timeout: float = 20.0
    max_retries: int = 3
    retry_backoff: float = 1.0
    _client: "AlphaVantageClient | None" = None

    def __post_init__(self) -> None:
        if not self.api_key:
            self.api_key = os.getenv("ALPHA_VANTAGE_API_KEY")
        if not self.api_key:
            raise ValueError(
                "Alpha Vantage API key not configured.\n"
                "Set ALPHA_VANTAGE_API_KEY environment variable or pass api_key parameter.\n"
                "Get a free key at: https://www.alphavantage.co/api/"
            )

    def _get_client(self) -> "AlphaVantageClient":
        """Lazily initialize and return the client."""
        if self._client is None:
            object.__setattr__(self, "_client", None)
            cfg = AlphaConfig(
                api_key=self.api_key or "",  # type: ignore
                timezone=self.timezone,
                adjusted=True,
                extended_hours=True,
                session=self.session,  # Pass session to config
                timeout=int(self.timeout),
            )
            client = AlphaVantageClient(
                cfg, max_retries=self.max_retries, retry_backoff=self.retry_backoff
            )
            object.__setattr__(self, "_client", client)
        return self._client

    def fetch(
        self, symbol: str, start: datetime, end: datetime, interval: str
    ) -> pd.DataFrame:
        """Fetch OHLCV data from Alpha Vantage.

        Automatically handles:
        - Response validation (detects API errors before parsing)
        - Rate limiting (5 req/min for free tier)
        - Monthly pagination for deep intraday history
        - Data type conversion and normalization

        Args:
            symbol: Stock ticker (e.g., 'AAPL', 'CRWD', 'IBM')
            start: Start datetime (UTC)
            end: End datetime (UTC)
            interval: Time interval. Supported values:
                Intraday: '1min', '5min', '10min', '15min', '30min', '60min', '1h'
                Daily/Higher: '1d', '1day', 'daily', '1w', '1week', 'weekly',
                            '1mo', '1month', 'monthly'

        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume
            Sorted by timestamp in ascending order.

        Raises:
            ValueError: If API key missing, symbol invalid, or date range invalid
            RuntimeError: If API throttles, returns error, or response format unexpected
        """
        if start >= end:
            raise ValueError("start must be earlier than end")

        client = self._get_client()

        try:
            df = client.fetch(
                symbol=symbol,
                start=start,
                end=end,
                interval=interval,
                use_month_paging=True,
                timezone=self.timezone,
            )

            if df.empty:
                raise ValueError(
                    f"No data returned from Alpha Vantage.\n"
                    f"Symbol: {symbol}\n"
                    f"Date range: {start.date()} to {end.date()}\n"
                    f"Interval: {interval}\n"
                    f"Possible causes: Invalid symbol, date range too old, or interval not supported."
                )

            return df[["timestamp", "open", "high", "low", "close", "volume"]]

        except RuntimeError as e:
            # API-level error (throttle, policy message, etc.)
            raise RuntimeError(f"Alpha Vantage API error: {str(e)}") from e

        except KeyError as e:
            # Response format issue (unexpected JSON structure)
            raise ValueError(
                f"Unexpected Alpha Vantage response format.\n"
                f"Missing expected key: {str(e)}\n"
                f"This may indicate API changes or an unsupported interval."
            ) from e

        except Exception as e:
            # Generic error
            raise RuntimeError(
                f"Alpha Vantage data fetch failed for {symbol}:\n{str(e)}"
            ) from e


# Foolproof Alpha Vantage Client (NEW)
# Handles interval normalization, rate limiting, pagination, and error handling

INTRADAY_ALLOWED = {"1min", "5min", "15min", "30min", "60min"}  # per API docs

RESP_KEYS = {
    "TIME_SERIES_DAILY": "Time Series (Daily)",
    "TIME_SERIES_WEEKLY": "Weekly Time Series",
    "TIME_SERIES_MONTHLY": "Monthly Time Series",
}

INTRADAY_RESP_KEYS = {
    "1min": "Time Series (1min)",
    "5min": "Time Series (5min)",
    "15min": "Time Series (15min)",
    "30min": "Time Series (30min)",
    "60min": "Time Series (60min)",
}

COLUMN_MAP = {
    "1. open": "open",
    "2. high": "high",
    "3. low": "low",
    "4. close": "close",
    "5. volume": "volume",
    "5. adjusted close": "adjusted_close",
    "6. volume": "volume",
    "7. dividend amount": "dividend",
}


@dataclass
class AlphaConfig:
    """Configuration for foolproof Alpha Vantage client."""

    api_key: str
    base_url: str = "https://www.alphavantage.co/query"
    per_minute_limit: int = 5  # free tier
    session: Optional[requests.Session] = None
    timeout: int = 20
    # intraday options
    adjusted: bool = True
    extended_hours: bool = True
    timezone: str = "US/Eastern"  # IANA timezone identifier


# ============================================================================
# CENTRALIZED RATE LIMITER (Singleton Pattern)
# ============================================================================


class RateLimiter:
    """
    Centralized singleton rate limiter for all data providers.
    Enforces per-minute and per-day call limits with logging.

    This is a singleton class - one instance per provider type.
    """

    _instances: Dict[str, "RateLimiter"] = {}

    def __new__(
        cls,
        provider_name: str,
        calls_per_minute: int,
        calls_per_day: Optional[int] = None,
    ):
        """Singleton pattern - return existing instance for provider or create new one."""
        if provider_name not in cls._instances:
            instance = super().__new__(cls)
            cls._instances[provider_name] = instance
        return cls._instances[provider_name]

    def __init__(
        self,
        provider_name: str,
        calls_per_minute: int,
        calls_per_day: Optional[int] = None,
    ):
        """Initialize rate limiter for a provider."""
        if hasattr(self, "_initialized"):
            return  # Already initialized (singleton)

        self.provider_name = provider_name
        self.calls_per_minute = calls_per_minute
        self.calls_per_day = calls_per_day
        self.minute_calls: List[float] = []
        self.daily_calls: List[float] = []
        self.total_sleep_time = 0.0
        self.total_waits = 0
        self._initialized = True

        logger.info(
            f"[RATE_LIMITER] Initialized for {provider_name}: {calls_per_minute}/min"
            + (f", {calls_per_day}/day" if calls_per_day else "")
        )

    def wait_if_needed(self) -> float:
        """
        Wait if rate limit is reached, then record this call.

        Returns:
            Sleep time in seconds (0 if no wait needed)
        """
        now = time.time()
        sleep_time = 0.0

        # Per-minute limit check
        # Remove calls older than 60 seconds
        self.minute_calls = [t for t in self.minute_calls if now - t < 60]

        if len(self.minute_calls) >= self.calls_per_minute:
            # Calculate sleep time until oldest call expires
            sleep_time = max(60 - (now - self.minute_calls[0]) + 0.5, 0.5)

            logger.warning(
                f"[RATE_LIMITER] {self.provider_name}: Rate limit reached "
                f"({len(self.minute_calls)}/{self.calls_per_minute} calls/min). "
                f"Sleeping {sleep_time:.1f}s..."
            )

            time.sleep(sleep_time)
            self.total_sleep_time += sleep_time
            self.total_waits += 1

            # Clear old calls after waiting
            self.minute_calls = []

        # Per-day limit check (if configured)
        if self.calls_per_day:
            # Remove calls older than 24 hours
            self.daily_calls = [t for t in self.daily_calls if now - t < 86400]

            if len(self.daily_calls) >= self.calls_per_day:
                # Wait until oldest call expires (24 hours)
                daily_sleep = max(86400 - (now - self.daily_calls[0]) + 60, 60)

                logger.error(
                    f"[RATE_LIMITER] {self.provider_name}: Daily rate limit reached "
                    f"({len(self.daily_calls)}/{self.calls_per_day} calls/day). "
                    f"Sleeping {daily_sleep/60:.1f} minutes..."
                )

                time.sleep(daily_sleep)
                self.total_sleep_time += daily_sleep
                self.total_waits += 1

                # Clear old calls after waiting
                self.daily_calls = []

        # Record this call
        self.minute_calls.append(now)
        if self.calls_per_day:
            self.daily_calls.append(now)

        return sleep_time

    def get_stats(self) -> Dict[str, Any]:
        """Get rate limiter statistics."""
        return {
            "provider": self.provider_name,
            "current_minute_calls": len(self.minute_calls),
            "calls_per_minute": self.calls_per_minute,
            "current_daily_calls": (
                len(self.daily_calls) if self.calls_per_day else None
            ),
            "calls_per_day": self.calls_per_day,
            "total_waits": self.total_waits,
            "total_sleep_time": self.total_sleep_time,
        }

    def reset_stats(self):
        """Reset statistics (keeps rate limiting state)."""
        self.total_sleep_time = 0.0
        self.total_waits = 0


class AlphaRateLimiter:
    """
    Legacy rate limiter - kept for backward compatibility.
    Now delegates to centralized RateLimiter.
    """

    def __init__(self, per_minute: int):
        self.rate_limiter = RateLimiter("alpha_vantage", per_minute, calls_per_day=500)
        self.per_minute = per_minute

    def wait(self):
        """Wait if necessary, then record this call."""
        self.rate_limiter.wait_if_needed()


class AlphaVantageClient:
    """
    Foolproof Alpha Vantage API client.

    Handles interval normalization, rate limiting, pagination, and error handling.
    """

    def __init__(
        self, cfg: AlphaConfig, max_retries: int = 3, retry_backoff: float = 1.0
    ):
        if not cfg.api_key:
            raise ValueError("Alpha Vantage API key not configured")
        self.cfg = cfg
        self.rate = AlphaRateLimiter(cfg.per_minute_limit)
        self.http = cfg.session or requests.Session()
        self.max_retries = max_retries
        self.retry_backoff = retry_backoff

    @staticmethod
    def _normalize_interval(interval: str) -> Dict[str, Any]:
        """
        Normalize interval input to API function and parameters.

        Examples:
        - "1h" → TIME_SERIES_INTRADAY, interval="60min"
        - "1d" → TIME_SERIES_DAILY
        - "10min" → TIME_SERIES_INTRADAY, interval="5min", resample to 10T

        Returns:
            Dict with keys: function, interval, resample
        """
        iv = interval.lower().strip()

        # Aliases for 60-minute
        if iv in {"1h", "60min"}:
            return {
                "function": "TIME_SERIES_INTRADAY",
                "interval": "60min",
                "resample": None,
            }

        # Daily
        if iv in {"1d", "1day", "daily"}:
            return {"function": "TIME_SERIES_DAILY", "interval": None, "resample": None}

        # Weekly
        if iv in {"1w", "1week", "weekly"}:
            return {
                "function": "TIME_SERIES_WEEKLY",
                "interval": None,
                "resample": None,
            }

        # Monthly
        if iv in {"1mo", "1month", "monthly"}:
            return {
                "function": "TIME_SERIES_MONTHLY",
                "interval": None,
                "resample": None,
            }

        # 10-minute (emulated from 5-min + resample)
        if iv == "10min":
            return {
                "function": "TIME_SERIES_INTRADAY",
                "interval": "5min",
                "resample": "10T",
            }

        # Direct intraday
        if iv in INTRADAY_ALLOWED:
            return {
                "function": "TIME_SERIES_INTRADAY",
                "interval": iv,
                "resample": None,
            }

        raise ValueError(f"Unsupported interval '{interval}'")

    def _build_params(
        self,
        function: str,
        symbol: str,
        interval: Optional[str],
        outputsize: str = "compact",
        month: Optional[str] = None,
        timezone: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Build query parameters for API request."""
        p = {"function": function, "symbol": symbol, "apikey": self.cfg.api_key}

        if timezone is None:
            timezone = self.cfg.timezone

        if function == "TIME_SERIES_INTRADAY":
            p["interval"] = interval
            p["outputsize"] = outputsize
            p["adjusted"] = str(self.cfg.adjusted).lower()
            p["extended_hours"] = str(self.cfg.extended_hours).lower()
            p["timezone"] = timezone
            if month:
                p["month"] = month
        elif function == "TIME_SERIES_DAILY":
            p["outputsize"] = outputsize

        return p

    @staticmethod
    def _assert_ok(data: Dict[str, Any]):
        """Check for API errors and raise actionable exceptions."""
        if isinstance(data, dict):
            if "Error Message" in data:
                raise RuntimeError(f"Alpha Vantage error: {data['Error Message']}")
            if "Note" in data:
                raise RuntimeError(f"Alpha Vantage rate limit: {data['Note']}")
            if "Information" in data:
                raise RuntimeError(f"Alpha Vantage info: {data['Information']}")

    @staticmethod
    def _to_frame(series_dict: Dict[str, Dict[str, str]]) -> pd.DataFrame:
        """
        Convert Alpha Vantage time series dict to numeric OHLCV DataFrame.

        String-typed OHLCV values are converted to floats, timestamps are parsed.
        """
        if not series_dict:
            return pd.DataFrame()

        df = pd.DataFrame.from_dict(series_dict, orient="index")
        df.index = pd.to_datetime(df.index)
        df = df.rename(columns=COLUMN_MAP)

        # Convert OHLCV columns to numeric
        for c in [
            "open",
            "high",
            "low",
            "close",
            "volume",
            "adjusted_close",
            "dividend",
        ]:
            if c in df.columns:
                df[c] = pd.to_numeric(df[c], errors="coerce")

        # Reset index and sort
        df = df.reset_index().rename(columns={"index": "timestamp"})
        df = df.sort_values("timestamp").dropna(subset=["close"])

        # Return only relevant columns
        cols = ["timestamp"] + [
            c for c in ["open", "high", "low", "close", "volume"] if c in df.columns
        ]
        return df[cols]

    def _extract_series(
        self, function: str, interval: Optional[str], data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Extract the time series data from API response.

        Raises KeyError with diagnostic info if expected key not found.
        """
        if function == "TIME_SERIES_INTRADAY":
            key = INTRADAY_RESP_KEYS[interval]
        else:
            key = RESP_KEYS[function]

        if key not in data:
            # Help with diagnostics
            keys = ", ".join(data.keys())
            raise KeyError(f"Expected key '{key}' not in response. Got keys: {keys}")

        return data[key]

    def fetch(
        self,
        symbol: str,
        start: datetime,
        end: datetime,
        interval: str,
        use_month_paging: bool = True,
        timezone: Optional[str] = None,
    ) -> pd.DataFrame:
        """
        Fetch OHLCV data for a symbol over a time range in a given interval.

        Args:
            symbol: Stock ticker (e.g., "IBM", "AAPL")
            start: Start datetime (UTC)
            end: End datetime (UTC)
            interval: Interval string (e.g., "5min", "1h", "1d", "1w")
            use_month_paging: If True, page intraday requests by month (recommended)
            timezone: IANA timezone identifier (e.g., "US/Eastern", "Europe/London").
                     If None, defaults to config timezone (default: "US/Eastern")

        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume

        Raises:
            ValueError: Invalid interval
            RuntimeError: API error or rate limit
            KeyError: Unexpected response format
        """
        if timezone is None:
            timezone = self.cfg.timezone

        norm = self._normalize_interval(interval)
        function, api_interval, resample = (
            norm["function"],
            norm["interval"],
            norm["resample"],
        )

        def _call(params: Dict[str, Any]) -> Dict[str, Any]:
            """Make a single API call with rate limiting and retries."""
            last_error = None
            for attempt in range(self.max_retries + 1):
                try:
                    self.rate.wait()
                    resp = self.http.get(
                        self.cfg.base_url, params=params, timeout=self.cfg.timeout
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    self._assert_ok(data)
                    return data
                except (requests.exceptions.RequestException, RuntimeError) as e:
                    last_error = e
                    if attempt < self.max_retries:
                        time.sleep(self.retry_backoff * (attempt + 1))
                    else:
                        raise RuntimeError(str(e)) from e
            # Should not reach here, but just in case
            raise (
                RuntimeError(str(last_error))
                if last_error
                else RuntimeError("Unknown error")
            )

        frames = []

        if function == "TIME_SERIES_INTRADAY" and use_month_paging:
            # Build month list covering the requested window
            first_month = datetime(start.year, start.month, 1)
            last_month = datetime(end.year, end.month, 1)
            months = []
            cur = first_month

            while cur <= last_month:
                months.append(cur.strftime("%Y-%m"))
                # Add ~32 days then normalize to 1st of month
                from datetime import timedelta

                nxt = cur + timedelta(days=32)
                cur = datetime(nxt.year, nxt.month, 1)

            # Fetch each month
            for m in months:
                print(f"  Fetching {api_interval} for {m}...")
                params = self._build_params(
                    function,
                    symbol,
                    api_interval,
                    outputsize="full",
                    month=m,
                    timezone=timezone,
                )
                data = _call(params)
                series = self._extract_series(function, api_interval, data)
                frames.append(self._to_frame(series))
        else:
            # Single call (daily, weekly, monthly, or intraday without pagination)
            print(f"  Fetching {function}...")
            params = self._build_params(
                function, symbol, api_interval, outputsize="full", timezone=timezone
            )
            data = _call(params)
            series = self._extract_series(function, api_interval, data)
            frames.append(self._to_frame(series))

        # Combine frames
        if not frames:
            return pd.DataFrame(
                columns=["timestamp", "open", "high", "low", "close", "volume"]
            )

        df = pd.concat(frames, ignore_index=True)
        df = df.drop_duplicates(subset=["timestamp"]).sort_values("timestamp")

        # Optional resample (e.g., 10min from 5min)
        if resample:
            print(f"  Resampling to {resample}...")
            idxed = df.set_index("timestamp")
            agg = {
                "open": "first",
                "high": "max",
                "low": "min",
                "close": "last",
            }
            if "volume" in idxed.columns:
                agg["volume"] = "sum"
            df = idxed.resample(resample, label="right", closed="right").agg(agg)
            df = df.dropna(subset=["close"]).reset_index()

        # Trim to requested window
        mask = (df["timestamp"] >= pd.Timestamp(start)) & (
            df["timestamp"] <= pd.Timestamp(end)
        )
        df = df.loc[mask].reset_index(drop=True)

        print(f"  Retrieved {len(df)} bars")
        return df


# ============================================================================
# FINNHUB PROVIDER (Primary Real-time Data Source)
# ============================================================================


class FinnhubProvider:
    """
    Finnhub API data provider using official finnhub-python SDK.

    Rate Limits (Free Tier):
    - 60 API calls/minute
    - Real-time data for US markets
    - Historical intraday and daily data

    Supported Resolutions:
    - '1', '5', '15', '30', '60', '240' (4-hour ⭐), 'D', 'W', 'M'
    """

    def __init__(self, api_key: str = None):
        """
        Initialize Finnhub provider using official SDK.

        Args:
            api_key: Your Finnhub API key

        Raises:
            ImportError: If finnhub-python package not installed
            ValueError: If API key is missing
        """
        if not FINNHUB_AVAILABLE:
            raise ImportError(
                "Finnhub provider requires finnhub-python package.\n"
                "Install with: pip install finnhub-python"
            )

        if not api_key:
            api_key = os.getenv("FINNHUB_API_KEY")
        if not api_key:
            raise ValueError(
                "Finnhub API key not configured.\n"
                "Set FINNHUB_API_KEY environment variable or pass api_key parameter.\n"
                "Get a free key at: https://finnhub.io/"
            )

        self.api_key = api_key
        self.client = finnhub.Client(api_key=api_key)
        self.name = "Finnhub"

        # Rate limiting (free tier) - SDK handles this internally but we track for logging
        self.calls_per_minute = 60
        self.call_timestamps: List[float] = []

        logger.info(f"Initialized {self.name} provider with official SDK")

    def _rate_limit_check(self):
        """Track API calls for logging purposes (SDK handles actual rate limiting)."""
        now = time.time()
        # Remove timestamps older than 1 minute
        self.call_timestamps = [ts for ts in self.call_timestamps if now - ts < 60]

        if len(self.call_timestamps) >= self.calls_per_minute:
            logger.warning(
                f"Approaching rate limit: {len(self.call_timestamps)} calls in last minute"
            )

        self.call_timestamps.append(now)

    def fetch(
        self, symbol: str, start: datetime, end: datetime, interval: str = "daily"
    ) -> pd.DataFrame:
        """
        Fetch stock data from Finnhub API using official SDK.

        Args:
            symbol: Stock ticker (e.g., 'AAPL')
            start: Start datetime
            end: End datetime
            interval: Time interval ('daily', '1min', '5min', '4h', etc.)

        Returns:
            DataFrame with OHLCV data
        """
        self._rate_limit_check()

        # Convert datetime to unix timestamp for Finnhub API
        start_ts = int(start.timestamp())
        end_ts = int(end.timestamp())

        # Map our interval format to Finnhub SDK format
        resolution_map = {
            "daily": "D",
            "day": "D",
            "1min": "1",
            "5min": "5",
            "15min": "15",
            "30min": "30",
            "60min": "60",
            "hourly": "60",
            "4h": "240",  # 4 hours = 240 minutes ⭐ CRITICAL for Wave Analogy
            "4hour": "240",
            "weekly": "W",
            "monthly": "M",
        }

        resolution = resolution_map.get(interval.lower(), "D")

        try:
            # Use official SDK - this should handle authentication properly
            res = self.client.stock_candles(
                symbol=symbol.upper(), resolution=resolution, _from=start_ts, to=end_ts
            )

            # Check for API errors
            if res.get("s") == "no_data":
                logger.warning(f"No data available for {symbol} from {start} to {end}")
                return pd.DataFrame()

            if res.get("s") != "ok":
                raise ValueError(f"Finnhub API error: {res}")

            # Convert SDK response to DataFrame
            df = pd.DataFrame(
                {
                    "timestamp": pd.to_datetime(res["t"], unit="s"),
                    "open": res["o"],
                    "high": res["h"],
                    "low": res["l"],
                    "close": res["c"],
                    "volume": res["v"],
                }
            )

            # Sort by timestamp and set as index
            df = df.sort_values("timestamp")
            df.set_index("timestamp", inplace=True)

            logger.info(f"Fetched {len(df)} candles for {symbol} from Finnhub SDK")
            return df

        except Exception as e:
            logger.error(f"Finnhub SDK error for {symbol}: {e}")
            raise


# ============================================================================
# POLYGON.IO PROVIDER (Secondary Data Source with Better Free Tier)
# ============================================================================


class PolygonProvider:
    """
    Polygon.io API data provider for stock market data.

    Rate Limits (Free Tier):
    - 5 API calls/minute
    - 2 years of historical data
    - US stocks included (better than Finnhub free tier)

    Supported Resolutions:
    - 'minute', 'hour', 'day', 'week', 'month', 'quarter', 'year'
    """

    def __init__(self, api_key: str):
        """
        Initialize Polygon.io provider.

        Args:
            api_key: Your Polygon.io API key

        Raises:
            ImportError: If polygon-api-client package not installed
            ValueError: If API key is missing
        """
        if not POLYGON_AVAILABLE:
            raise ImportError(
                "Polygon provider requires polygon-api-client package.\n"
                "Install with: pip install polygon-api-client"
            )

        if not api_key:
            api_key = os.getenv("POLYGON_API_KEY")
        if not api_key:
            raise ValueError(
                "Polygon.io API key not configured.\n"
                "Set POLYGON_API_KEY environment variable or pass api_key parameter.\n"
                "Get a free key at: https://polygon.io/"
            )

        self.api_key = api_key
        self.client = RESTClient(api_key=api_key)
        self.name = "Polygon"

        # Use centralized rate limiter (singleton)
        self.rate_limiter = RateLimiter("polygon", calls_per_minute=5)

        logger.info(f"Initialized {self.name} provider")

    def _rate_limit_check(self):
        """
        Enforce rate limits using centralized RateLimiter.
        """
        self.rate_limiter.wait_if_needed()

    @staticmethod
    def _convert_interval(interval: str) -> tuple[int, str]:
        """
        Convert Alpha Vantage/standard interval format to Polygon format.

        Returns:
            Tuple of (multiplier, timespan)

        Examples:
        - '1min' → (1, 'minute')
        - '5min' → (5, 'minute')
        - '60min', '1h' → (1, 'hour')
        - 'daily', '1d' → (1, 'day')
        - 'weekly', '1w' → (1, 'week')
        """
        iv = interval.lower().strip()

        interval_map = {
            "1min": (1, "minute"),
            "5min": (5, "minute"),
            "10min": (10, "minute"),
            "15min": (15, "minute"),
            "30min": (30, "minute"),
            "240min": (4, "hour"),
            "60min": (1, "hour"),
            "1h": (1, "hour"),
            "4h": (4, "hour"),
            "daily": (1, "day"),
            "1d": (1, "day"),
            "1day": (1, "day"),
            "weekly": (1, "week"),
            "1w": (1, "week"),
            "1week": (1, "week"),
            "monthly": (1, "month"),
            "1mo": (1, "month"),
            "1month": (1, "month"),
        }

        return interval_map.get(iv, (1, "day"))

    @staticmethod
    def _format_date(dt: datetime) -> str:
        """Convert datetime to Polygon API date format (YYYY-MM-DD)."""
        return dt.strftime("%Y-%m-%d")

    def fetch(
        self, symbol: str, start: datetime, end: datetime, interval: str
    ) -> pd.DataFrame:
        """
        Fetch OHLCV data from Polygon.io.

        Args:
            symbol: Stock ticker (e.g., 'CRWD', 'AAPL')
            start: Start datetime
            end: End datetime
            interval: Time interval (e.g., 'daily', '1min', '5min', '60min')

        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume

        Raises:
            ValueError: If API returns error or data validation fails
            RuntimeError: If API request fails
        """
        try:
            # Safety: ensure yfinance is available at runtime
            if not YFINANCE_AVAILABLE or yf is None:
                raise ImportError("yfinance package not available")
            # Rate limiting
            self._rate_limit_check()

            # Convert interval format
            multiplier, timespan = self._convert_interval(interval)

            # Format dates
            from_date = self._format_date(start)
            to_date = self._format_date(end)

            logger.info(
                f"Fetching {symbol} from {from_date} to {to_date} ({multiplier}{timespan})"
            )

            # API call
            aggs = []
            try:
                response = self.client.get_aggs(
                    ticker=symbol.upper(),
                    multiplier=multiplier,
                    timespan=timespan,
                    from_=from_date,
                    to=to_date,
                    limit=50000,  # Max results
                )

                # Collect all results
                for agg in response:
                    aggs.append(agg)

            except Exception as api_error:
                raise ValueError(f"Polygon API error: {str(api_error)}")

            if not aggs:
                raise ValueError(
                    f"No data returned from Polygon.io.\n"
                    f"Symbol: {symbol}\n"
                    f"Date range: {from_date} to {to_date}\n"
                    f"Possible causes: Invalid symbol, no data available, or API key issue"
                )

            # Convert to DataFrame
            data = []
            for agg in aggs:
                data.append(
                    {
                        "timestamp": pd.to_datetime(agg.timestamp, unit="ms"),
                        "open": agg.open,
                        "high": agg.high,
                        "low": agg.low,
                        "close": agg.close,
                        "volume": agg.volume,
                    }
                )

            df = pd.DataFrame(data)

            # Sort by timestamp
            df = df.sort_values("timestamp").reset_index(drop=True)

            # Validate data
            self._validate_data(df)

            logger.info(f"Successfully fetched {len(df)} records from {self.name}")
            return df

        except Exception as e:
            logger.error(f"Polygon fetch error: {str(e)}")
            raise RuntimeError(
                f"Polygon data fetch failed for {symbol}: {str(e)}"
            ) from e

    def _validate_data(self, df: pd.DataFrame) -> bool:
        """
        Validate OHLCV data integrity.

        Checks:
        1. Required columns present
        2. No excessive NaN values
        3. Price hierarchy (high ≥ close ≥ low)
        4. Positive volume
        """
        required = ["timestamp", "open", "high", "low", "close", "volume"]

        # Check columns
        if not all(col in df.columns for col in required):
            raise ValueError(f"Missing required columns. Found: {df.columns.tolist()}")

        # Check NaN (allow small amount, fill forward/back)
        if df[["open", "high", "low", "close", "volume"]].isna().any().any():
            logger.warning("NaN values detected - filling forward/backward")
            df.fillna(method="ffill", inplace=True)
            df.fillna(method="bfill", inplace=True)

        # Validate price hierarchy
        invalid_high = (df["high"] < df["close"]) | (df["high"] < df["low"])
        if invalid_high.any():
            raise ValueError(
                f"Invalid price hierarchy detected in {invalid_high.sum()} rows"
            )

        # Validate volume (allow zero volume for some bars)
        if (df["volume"] < 0).any():
            raise ValueError("Negative volume detected")

        return True

    def get_es_futures(
        self, days_back: int = 365, interval: str = "day"
    ) -> pd.DataFrame:
        """
        Fetch ES1! continuous E-mini S&P 500 futures data.

        Args:
            days_back: Number of days of historical data (default: 365)
            interval: Time interval - 'day' for daily, 'minute' for 1min, etc.

        Returns:
            DataFrame with columns: timestamp, Open, High, Low, Close, Volume
            (Note: Capitalized columns for consistency with other providers)

        Raises:
            ValueError: If no data available or API fails
        """
        symbol = "ES1!"  # CME front-month continuous E-mini S&P 500 futures
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days_back)

        try:
            # Check if API key is available
            if not self.api_key:
                raise ValueError("No Polygon API key - falling back to yfinance")

            # Rate limiting
            self._rate_limit_check()

            # Convert to milliseconds timestamp for Polygon API
            from_ms = int(start_date.timestamp() * 1000)
            to_ms = int(end_date.timestamp() * 1000)

            logger.info(
                f"[ES_FUTURES] Fetching ES1! from Polygon ({days_back} days back, {interval})"
            )

            # Fetch using get_aggs
            aggs = []
            try:
                # Determine multiplier based on interval
                if interval.lower() in ["day", "daily", "1d"]:
                    multiplier, timespan = 1, "day"
                elif interval.lower() in ["minute", "1min"]:
                    multiplier, timespan = 1, "minute"
                elif interval.lower() in ["hour", "1h", "60min"]:
                    multiplier, timespan = 1, "hour"
                elif interval.lower() in ["4h", "4hour", "240min"]:
                    multiplier, timespan = 4, "hour"
                else:
                    multiplier, timespan = 1, "day"

                response = self.client.get_aggs(
                    ticker=symbol,
                    multiplier=multiplier,
                    timespan=timespan,
                    from_=from_ms,
                    to=to_ms,
                    limit=50000,
                )

                for agg in response:
                    aggs.append(agg)

            except Exception as api_error:
                raise ValueError(f"Polygon ES API error: {str(api_error)}")

            if not aggs:
                raise ValueError("No ES data returned from Polygon")

            # Convert to DataFrame
            data = []
            for agg in aggs:
                data.append(
                    {
                        "timestamp": pd.to_datetime(agg.timestamp, unit="ms"),
                        "Open": agg.open,
                        "High": agg.high,
                        "Low": agg.low,
                        "Close": agg.close,
                        "Volume": agg.volume,
                    }
                )

            df = pd.DataFrame(data)
            df = df.set_index("timestamp").sort_index()

            logger.info(f"✅ Polygon ES: {len(df)} bars ({interval})")
            return df

        except Exception as e:
            # Fallback to yfinance if Polygon fails
            logger.warning(f"⚠️ Polygon ES failed ({e}) - falling back to yfinance")

            if not YFINANCE_AVAILABLE:
                logger.error("yfinance not available for fallback")
                return pd.DataFrame()

            try:
                ticker = "ES=F"  # Yahoo ES continuous contract

                # Map interval to yfinance format
                if interval.lower() in ["day", "daily", "1d"]:
                    yf_interval = "1d"
                elif interval.lower() in ["hour", "1h", "60min"]:
                    yf_interval = "1h"
                elif interval.lower() in ["4h", "4hour", "240min"]:
                    yf_interval = "1h"  # yfinance doesn't support 4h, we'll resample
                else:
                    yf_interval = "1d"

                df = yf.download(
                    ticker, period=f"{days_back}d", interval=yf_interval, progress=False
                )

                if df.empty:
                    logger.error("yfinance ES fallback returned empty DataFrame")
                    return pd.DataFrame()

                # Handle MultiIndex columns from yfinance
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)

                # Ensure columns are capitalized
                df.columns = [str(col).capitalize() for col in df.columns]

                # If we need 4h and got 1h, resample
                if (
                    interval.lower() in ["4h", "4hour", "240min"]
                    and yf_interval == "1h"
                ):
                    df = (
                        df.resample("4h")
                        .agg(
                            {
                                "Open": "first",
                                "High": "max",
                                "Low": "min",
                                "Close": "last",
                                "Volume": "sum",
                            }
                        )
                        .dropna()
                    )

                logger.info(f"✅ yfinance ES: {len(df)} bars ({interval})")
                return df

            except Exception as yf_error:
                logger.error(f"yfinance ES fallback also failed: {yf_error}")
                return pd.DataFrame()

    def get_daily_open_close(self, symbol: str, date: str) -> Dict[str, Any]:
        """
        Get daily OHLCV for a specific date.

        Args:
            symbol: Stock ticker
            date: Date in YYYY-MM-DD format

        Returns:
            Dict with open, high, low, close, volume, afterHours, preMarket
        """
        self._rate_limit_check()

        try:
            result = self.client.get_daily_open_close_agg(symbol.upper(), date)
            return {
                "open": result.open,
                "high": result.high,
                "low": result.low,
                "close": result.close,
                "volume": result.volume,
                "afterHours": getattr(result, "afterHours", None),
                "preMarket": getattr(result, "preMarket", None),
            }
        except Exception as e:
            logger.error(f"Polygon daily open/close error: {e}")
            return {}


# ============================================================================
# YAHOO FINANCE PROVIDER (Free, No API Key)
# ============================================================================


@dataclass(slots=True)
class YahooFinanceProvider:
    """
    Yahoo Finance provider - completely free, no API key required.

    Benefits:
    - No rate limits for reasonable use
    - No API key needed
    - US and international stocks
    - Decades of historical data
    - Real-time quotes (15-min delay)
    """

    name: str = "Yahoo Finance"

    def __post_init__(self) -> None:
        """Initialize Yahoo Finance provider."""
        if not YFINANCE_AVAILABLE:
            raise ImportError(
                "yfinance package not installed.\n"
                "Install it with: pip install yfinance"
            )
        logger.info(f"✓ Initialized {self.name} provider (no API key required)")

    def _convert_interval(self, interval: str) -> str:
        """
        Convert standard interval format to Yahoo Finance format.

        Examples:
        - 'daily', '1d' → '1d'
        - '5min' → '5m'
        - '60min', '1h' → '1h'
        - '4h' → '1h' (will resample later)
        """
        iv = interval.lower().strip()

        interval_map = {
            "1min": "1m",
            "1m": "1m",
            "2min": "2m",
            "5min": "5m",
            "5m": "5m",
            "15min": "15m",
            "15m": "15m",
            "30min": "30m",
            "30m": "30m",
            "60min": "1h",
            "1h": "1h",
            "4h": "1h",  # Fetch 1h, resample to 4h later
            "90min": "90m",
            "daily": "1d",
            "1d": "1d",
            "1day": "1d",
            "weekly": "1wk",
            "1w": "1wk",
            "1week": "1wk",
            "monthly": "1mo",
            "1mo": "1mo",
            "1month": "1mo",
        }

        return interval_map.get(iv, "1d")

    def fetch(
        self, symbol: str, start: datetime, end: datetime, interval: str
    ) -> pd.DataFrame:
        """
        Fetch OHLCV data from Yahoo Finance.

        Enhancements:
        - Chunking for large 1H history (10K+ bars) due to yfinance intraday windowing
        - 4h resampling from 1h data (yfinance doesn't support 4h directly)
        - Cap intraday requests to 730d max (yfinance limit)
        - Robust timestamp normalization (Date/Datetime)

        Args:
            symbol: Stock ticker (e.g., 'CRWD', 'AAPL')
            start: Start datetime
            end: End datetime
            interval: Time interval (e.g., 'daily', '1min', '5min', '60min', '4h')

        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume

        Raises:
            ValueError: If no data returned or validation fails
            RuntimeError: If download fails
        """
        try:
            # Convert interval format
            yf_interval = self._convert_interval(interval)
            original_interval = interval.lower()

            def _normalize(df_in: pd.DataFrame) -> pd.DataFrame:
                tmp = df_in.reset_index()
                # Normalize timestamp column
                if "Date" in tmp.columns:
                    tmp = tmp.rename(columns={"Date": "timestamp"})
                elif "Datetime" in tmp.columns:
                    tmp = tmp.rename(columns={"Datetime": "timestamp"})
                elif "date" in tmp.columns:
                    tmp = tmp.rename(columns={"date": "timestamp"})
                else:
                    # Fallback: assume first column is the datetime after reset_index
                    tmp = tmp.rename(columns={tmp.columns[0]: "timestamp"})
                # Standardize column names (lowercase)
                tmp.columns = [
                    str(col).lower().replace(" ", "_") for col in tmp.columns
                ]
                # Drop adjusted close if present
                if "adj_close" in tmp.columns:
                    tmp = tmp.drop("adj_close", axis=1, errors="ignore")
                # Ensure timestamp dtype
                tmp["timestamp"] = pd.to_datetime(tmp["timestamp"])
                needed = [
                    c
                    for c in ["open", "high", "low", "close", "volume"]
                    if c in tmp.columns
                ]
                return tmp[["timestamp"] + needed]

            total_days = (end - start).days

            # Cap intraday historical to yfinance limit (730d max for 1h/4h and other intraday)
            intraday_intervals = ["1m", "5m", "15m", "30m", "1h", "60m"]
            if yf_interval in intraday_intervals and total_days > 730:
                logger.warning(
                    f"yfinance cap: {interval} {total_days}d >730d limit → using 730d"
                )
                end = start + timedelta(days=730)
                total_days = 730

            start_str = start.strftime("%Y-%m-%d")
            end_str = end.strftime("%Y-%m-%d")

            # Chunk only for 1H/hourly when requesting long history
            if yf_interval == "1h" and total_days > 730:
                dfs: List[pd.DataFrame] = []
                current_end = end
                max_chunks = 24  # safety to avoid infinite loops
                chunks = 0
                while current_end > start and chunks < max_chunks:
                    chunk_start = max(start, current_end - timedelta(days=730))
                    logger.info(
                        f"yfinance chunk: {symbol} {chunk_start.date()} → {current_end.date()} ({yf_interval})"
                    )
                    hist = yf.Ticker(symbol).history(
                        start=chunk_start.strftime("%Y-%m-%d"),
                        end=current_end.strftime("%Y-%m-%d"),
                        interval=yf_interval,
                        actions=False,
                        auto_adjust=False,
                    )
                    if hist is not None and not hist.empty:
                        dfs.append(_normalize(hist))
                    current_end = chunk_start - timedelta(days=1)
                    chunks += 1

                if not dfs:
                    raise ValueError(
                        f"No data returned from Yahoo Finance. Symbol: {symbol}, Interval: {interval}, "
                        f"Date range: {start_str} to {end_str}"
                    )

                df = pd.concat(dfs, ignore_index=True)
                df = (
                    df.drop_duplicates(subset=["timestamp"])
                    .sort_values("timestamp")
                    .reset_index(drop=True)
                )

                # Resample to 4h if requested
                if original_interval == "4h":
                    df = (
                        df.set_index("timestamp")
                        .resample("4H")
                        .agg(
                            {
                                "open": "first",
                                "high": "max",
                                "low": "min",
                                "close": "last",
                                "volume": "sum",
                            }
                        )
                        .dropna()
                        .reset_index()
                    )
                    df.columns = ["timestamp", "open", "high", "low", "close", "volume"]
                    logger.info(
                        f"yfinance 4h resample: {len(df)} bars from {len(dfs)} 1h chunks"
                    )
            else:
                # Single-range fetch for daily and small intraday requests
                logger.info(
                    f"Fetching {symbol} from {start_str} to {end_str} ({yf_interval})"
                )
                hist = yf.Ticker(symbol).history(
                    start=start_str,
                    end=end_str,
                    interval=yf_interval,
                    actions=False,
                    auto_adjust=False,
                )
                if hist is None or hist.empty:
                    raise ValueError(
                        f"No data returned from Yahoo Finance.\n"
                        f"Symbol: {symbol}\nDate range: {start_str} to {end_str}"
                    )
                df = _normalize(hist)

                # Resample to 4h if requested (for single-fetch case)
                if original_interval == "4h" and yf_interval == "1h":
                    df = (
                        df.set_index("timestamp")
                        .resample("4H")
                        .agg(
                            {
                                "open": "first",
                                "high": "max",
                                "low": "min",
                                "close": "last",
                                "volume": "sum",
                            }
                        )
                        .dropna()
                        .reset_index()
                    )
                    df.columns = ["timestamp", "open", "high", "low", "close", "volume"]
                    logger.info(f"yfinance 4h resample single: {len(df)} bars")

            # Validate required columns
            required_cols = ["timestamp", "open", "high", "low", "close", "volume"]
            if not all(col in df.columns for col in required_cols) or df.empty:
                raise ValueError(
                    f"Missing required columns or empty frame. Found: {df.columns.tolist()}"
                )

            logger.info(f"✓ Successfully fetched {len(df)} records from {self.name}")
            return df

        except Exception as e:
            logger.error(f"Yahoo Finance fetch error: {str(e)}")
            raise RuntimeError(
                f"Yahoo Finance data fetch failed for {symbol}: {str(e)}"
            ) from e


# ============================================================================
# DATA PROVIDER MANAGER (Automatic Fallback System)
# ============================================================================


class DataProviderManager:
    """
    Enhanced provider manager with transparent fallback tracking.

    Priority order:
    1. Polygon.io (primary) - 5 calls/min, 2 years history, US stocks
    2. Alpha Vantage (secondary) - 5 calls/min, 500/day, 20+ years history
    3. Yahoo Finance (unlimited fallback) - No API key, no rate limits! 🎉

    Automatically switches to next provider when rate limits are hit.
    """

    def __init__(
        self,
        finnhub_key: Optional[str] = None,
        polygon_key: Optional[str] = None,
        alpha_vantage_key: Optional[str] = None,
    ):
        """
        Initialize provider manager with multiple API keys.

        Args:
            finnhub_key: Finnhub API key (optional, reads from env) - currently not used
            polygon_key: Polygon.io API key (optional, reads from env)
            alpha_vantage_key: Alpha Vantage API key (optional, reads from env)
        """
        self.providers: Dict[str, Any] = {}
        self.provider_priority: List[str] = []  # Track priority order
        self.current_provider: Optional[str] = None
        self.failed_attempts: Dict[str, int] = {}
        self.provider_health: Dict[str, Dict[str, Any]] = {}
        self.failover_history: List[Dict[str, Any]] = []
        self.last_fetch_time: Optional[datetime] = None
        self.last_provider_used: Optional[str] = None
        self.last_failover_time: Optional[datetime] = None

        # Initialize providers (order does not determine priority; we'll compute priority later)
        # Initialize Polygon
        if polygon_key and POLYGON_AVAILABLE:
            try:
                self.providers["polygon"] = PolygonProvider(api_key=polygon_key)
                self.provider_priority.append("polygon")
                self.failed_attempts["polygon"] = 0
                self.provider_health["polygon"] = {
                    "status": "healthy",
                    "last_success": None,
                    "last_failure": None,
                    "consecutive_failures": 0,
                    "total_calls": 0,
                    "total_failures": 0,
                }
                logger.info("✅ Polygon provider initialized (PRIMARY)")
            except Exception as e:
                logger.warning(f"⚠️ Polygon init failed: {e}")
        elif POLYGON_AVAILABLE:
            logger.info("ℹ️ Polygon provider available but no API key provided")
        else:
            logger.info("ℹ️ Polygon provider not available (install polygon-api-client)")

        # Initialize Alpha Vantage
        if alpha_vantage_key:
            try:
                self.providers["alpha_vantage"] = AlphaVantageProvider(
                    api_key=alpha_vantage_key
                )
                self.provider_priority.append("alpha_vantage")
                self.failed_attempts["alpha_vantage"] = 0
                self.provider_health["alpha_vantage"] = {
                    "status": "healthy",
                    "last_success": None,
                    "last_failure": None,
                    "consecutive_failures": 0,
                    "total_calls": 0,
                    "total_failures": 0,
                }
                logger.info("✅ Alpha Vantage provider initialized (SECONDARY)")
            except Exception as e:
                logger.warning(f"⚠️ Alpha Vantage init failed: {e}")
        else:
            logger.info("ℹ️ Alpha Vantage provider not configured (no API key)")

        # Initialize Yahoo Finance (UNLIMITED - NO API KEY)
        if YFINANCE_AVAILABLE:
            try:
                self.providers["yahoo_finance"] = YahooFinanceProvider()
                self.provider_priority.append("yahoo_finance")
                self.failed_attempts["yahoo_finance"] = 0
                self.provider_health["yahoo_finance"] = {
                    "status": "healthy",
                    "last_success": None,
                    "last_failure": None,
                    "consecutive_failures": 0,
                    "total_calls": 0,
                    "total_failures": 0,
                }
                logger.info(
                    "✅ Yahoo Finance provider initialized (TERTIARY - UNLIMITED)"
                )
            except Exception as e:
                logger.warning(f"⚠️ Yahoo Finance init failed: {e}")
        else:
            logger.info("ℹ️ Yahoo Finance not available (install yfinance)")

        if not self.providers:
            raise RuntimeError(
                "❌ No data providers available. Install polygon-api-client, yfinance, or configure API keys."
            )

        # Compute priority: yfinance → alpha_vantage → polygon → finnhub (if available)
        desired_order = ["yahoo_finance", "alpha_vantage", "polygon", "finnhub"]
        available = [p for p in desired_order if p in self.providers]
        # Fallback to any discovered providers if not in desired list
        for p in self.providers.keys():
            if p not in available:
                available.append(p)
        self.provider_priority = available
        self.current_provider = (
            self.provider_priority[0] if self.provider_priority else None
        )
        logger.info(f"🎯 Active provider: {self.current_provider}")
        logger.info(
            f"📊 DataProviderManager ready with {len(self.providers)} provider(s)"
        )

    def fetch(
        self,
        symbol: str,
        start: datetime,
        end: datetime,
        interval: str = "daily",
        provider: Optional[str] = None,
    ) -> pd.DataFrame:
        """
        Fetch with intelligent fallback and comprehensive error tracking.

        NEW FEATURES:
        - Explicit failover logging
        - Rate limit detection with smart backoff
        - Provider health scoring
        - Transparent error propagation

        Args:
            symbol: Stock ticker
            start: Start datetime
            end: End datetime
            interval: Time interval (e.g., 'daily', '1min', '5min')
            provider: Specific provider to use (optional). If None, tries all in order.

        Returns:
            DataFrame with OHLCV data

        Raises:
            RuntimeError: If all providers fail
        """
        if provider and provider in self.providers:
            # User requested specific provider
            try:
                logger.info(f"🔄 Using requested provider: {provider}")
                df = self.providers[provider].fetch(symbol, start, end, interval)

                # Validate response
                if df is None or df.empty:
                    raise ValueError(f"Empty response from {provider}")

                self._record_success(provider)
                logger.info(f"✅ Success: {len(df)} candles from {provider}")
                return df
            except Exception as e:
                self._record_failure(provider, str(e))
                raise RuntimeError(
                    f"❌ Requested provider '{provider}' failed: {e}"
                ) from e

        # Attempt providers in priority order
        last_error = None

        for provider_name in self.provider_priority:
            if provider_name not in self.providers:
                continue

            try:
                logger.info(f"🔄 Attempting {provider_name} for {symbol}...")

                # Update health tracking
                if provider_name in self.provider_health:
                    self.provider_health[provider_name]["total_calls"] += 1

                # Special handling for Alpha Vantage 4h (resample from 60min)
                if provider_name == "alpha_vantage" and interval.lower() == "4h":
                    try:
                        logger.info(f"Alpha Vantage: Fetching 60min for 4h resample")
                        df_1h = self.providers[provider_name].fetch(
                            symbol, start, end, "60min"
                        )
                        if df_1h is not None and not df_1h.empty:
                            df = (
                                df_1h.set_index("timestamp")
                                .resample("4H")
                                .agg(
                                    {
                                        "open": "first",
                                        "high": "max",
                                        "low": "min",
                                        "close": "last",
                                        "volume": "sum",
                                    }
                                )
                                .dropna()
                                .reset_index()
                            )
                            df.columns = [
                                "timestamp",
                                "open",
                                "high",
                                "low",
                                "close",
                                "volume",
                            ]
                            logger.info(f"Alpha 4h resample: {len(df)} bars from 60min")
                        else:
                            raise ValueError("Empty 60min data for 4h resample")
                    except Exception as resample_error:
                        logger.warning(
                            f"Alpha 4h resample failed: {resample_error}, trying standard fetch"
                        )
                        df = self.providers[provider_name].fetch(
                            symbol, start, end, interval
                        )
                else:
                    df = self.providers[provider_name].fetch(
                        symbol, start, end, interval
                    )

                # Validate response
                if df is None or df.empty:
                    raise ValueError(f"Empty response from {provider_name}")

                self._record_success(provider_name)
                logger.info(f"✅ Success: {len(df)} candles from {provider_name}")
                return df

            except Exception as e:
                error_str = str(e).lower()
                last_error = e

                # Classify error type
                if any(
                    x in error_str
                    for x in ["429", "rate limit", "throttle", "too many"]
                ):
                    logger.warning(
                        f"⚠️ {provider_name} rate limited - switching to next provider"
                    )
                    self._record_failure(provider_name, "rate_limit")
                    self._record_failover(provider_name, "rate_limit")
                    continue

                elif any(x in error_str for x in ["timeout", "connection", "network"]):
                    logger.warning(
                        f"⚠️ {provider_name} timeout - switching to next provider"
                    )
                    self._record_failure(provider_name, "timeout")
                    self._record_failover(provider_name, "timeout")
                    continue

                else:
                    logger.error(f"❌ {provider_name} error: {e}")
                    self._record_failure(provider_name, "unknown_error")
                    self._record_failover(provider_name, f"error: {str(e)[:50]}")
                    continue

        # All providers failed - update health
        for provider_name in self.provider_priority:
            if provider_name in self.provider_health:
                self.provider_health[provider_name]["status"] = "down"

        # Comprehensive error message
        error_msg = (
            f"❌ ALL PROVIDERS FAILED for {symbol}\n"
            f"Failed attempts: {self.failed_attempts}\n"
            f"Last error: {last_error}"
        )
        logger.error(error_msg)
        raise RuntimeError(error_msg) from last_error

    def _record_success(self, provider: str):
        """Record successful fetch and update health status."""
        self.failed_attempts[provider] = 0
        self.current_provider = provider
        self.last_provider_used = provider
        self.last_fetch_time = datetime.now()

        if provider in self.provider_health:
            self.provider_health[provider]["status"] = "healthy"
            self.provider_health[provider]["last_success"] = datetime.now()
            self.provider_health[provider]["consecutive_failures"] = 0

        logger.debug(f"✅ {provider} health: HEALTHY")

    def _record_failure(self, provider: str, reason: str):
        """Record failure and degrade health status if needed."""
        self.failed_attempts[provider] = self.failed_attempts.get(provider, 0) + 1

        if provider in self.provider_health:
            self.provider_health[provider]["total_failures"] += 1
            self.provider_health[provider]["consecutive_failures"] = (
                self.failed_attempts[provider]
            )
            self.provider_health[provider]["last_failure"] = datetime.now()

            # Mark as degraded after 3 consecutive failures
            if self.failed_attempts[provider] >= 3:
                self.provider_health[provider]["status"] = "degraded"
                logger.warning(
                    f"⚠️ {provider} health: DEGRADED (3+ consecutive failures)"
                )
            elif self.failed_attempts[provider] >= 1:
                self.provider_health[provider]["status"] = "unstable"

        logger.debug(
            f"❌ {provider} failure #{self.failed_attempts[provider]}: {reason}"
        )

    def _record_failover(self, from_provider: str, reason: str):
        """Track failover events for monitoring dashboard."""
        failover_event = {
            "timestamp": datetime.now(),
            "from_provider": from_provider,
            "reason": reason,
            "failed_attempts": self.failed_attempts.get(from_provider, 0),
        }
        self.failover_history.append(failover_event)

        # Keep only last 50 failover events
        if len(self.failover_history) > 50:
            self.failover_history = self.failover_history[-50:]

        self.last_failover_time = datetime.now()
        logger.info(f"🔄 FAILOVER: {from_provider} → next provider (reason: {reason})")

    def get_provider_health(self) -> Dict[str, Dict[str, Any]]:
        """
        Get health status for all providers.

        Returns:
            Dictionary mapping provider names to health information
        """
        return self.provider_health.copy()

    def get_failover_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get recent failover history.

        Args:
            limit: Maximum number of recent failovers to return

        Returns:
            List of failover events, most recent first
        """
        return self.failover_history[-limit:][::-1]  # Most recent first

    def get_provider_status_summary(self) -> Dict[str, Any]:
        """
        Get comprehensive provider status summary for UI display.

        Returns:
            Dictionary with current provider, health, and recent failover info
        """
        # Get rate limiter stats for each provider
        rate_limiter_stats = {}
        for provider_name in self.providers.keys():
            try:
                if provider_name == "polygon" and hasattr(
                    self.providers["polygon"], "rate_limiter"
                ):
                    rate_limiter_stats[provider_name] = self.providers[
                        "polygon"
                    ].rate_limiter.get_stats()
                elif provider_name == "alpha_vantage":
                    # Try to get stats from AlphaVantageClient's rate limiter
                    try:
                        client = self.providers["alpha_vantage"]._get_client()
                        if hasattr(client, "rate") and hasattr(
                            client.rate, "rate_limiter"
                        ):
                            rate_limiter_stats[provider_name] = (
                                client.rate.rate_limiter.get_stats()
                            )
                    except:
                        pass
            except Exception:
                pass

        return {
            "current_provider": self.current_provider,
            "last_provider_used": self.last_provider_used,
            "last_fetch_time": (
                self.last_fetch_time.isoformat() if self.last_fetch_time else None
            ),
            "last_failover_time": (
                self.last_failover_time.isoformat() if self.last_failover_time else None
            ),
            "provider_health": self.provider_health.copy(),
            "recent_failovers": self.get_failover_history(limit=5),
            "rate_limiter_stats": rate_limiter_stats,
        }

    def get_provider_status(self) -> Dict[str, Any]:
        """
        Enhanced status with health scoring.

        Returns:
            Dictionary with current provider, health scores, and failover history
        """
        status = {
            "current": self.current_provider,
            "available_providers": list(self.providers.keys()),
            "failed_attempts": self.failed_attempts.copy(),
            "failover_history": self.failover_history[-10:],  # Last 10 events
            "provider_health": {},
        }

        # Calculate health scores
        for provider in self.providers:
            failures = self.failed_attempts.get(provider, 0)
            if failures == 0:
                health = "healthy"
            elif failures < 3:
                health = "unstable"
            elif failures < 5:
                health = "degraded"
            else:
                health = "down"

            status["provider_health"][provider] = {
                "status": health,
                "consecutive_failures": failures,
            }

        return status

    def reset_provider_health(self, provider: Optional[str] = None):
        """
        Manual health reset for testing/recovery.

        Args:
            provider: Specific provider to reset (None = reset all)
        """
        if provider:
            if provider in self.failed_attempts:
                self.failed_attempts[provider] = 0
                if provider in self.provider_health:
                    self.provider_health[provider]["status"] = "healthy"
                    self.provider_health[provider]["consecutive_failures"] = 0
                logger.info(f"🔄 Reset health for {provider}")
            else:
                logger.warning(f"⚠️ Provider '{provider}' not found")
        else:
            # Reset all providers
            for p in self.providers:
                self.failed_attempts[p] = 0
                if p in self.provider_health:
                    self.provider_health[p]["status"] = "healthy"
                    self.provider_health[p]["consecutive_failures"] = 0
            logger.info("🔄 Reset health for all providers")
