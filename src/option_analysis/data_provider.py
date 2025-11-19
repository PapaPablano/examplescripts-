"""
Resilient Data Provider with Rate Limiting and Caching

Provides robust data fetching from external APIs (Alpha Vantage, Finnhub, etc.)
with automatic retry, rate limiting, caching, and fallback mechanisms.

Author: ML Analysis Platform Team
Date: October 28, 2025
"""

from __future__ import annotations
from pathlib import Path
from typing import Optional, Dict, Any
import pandas as pd
import requests
import time
import logging
import functools
import os
from datetime import datetime, timedelta
import hashlib
import json

logger = logging.getLogger(__name__)


def with_retry(tries: int = 3, backoff: float = 2.0, exceptions: tuple = (Exception,)):
    """
    Decorator for automatic retry with exponential backoff.
    
    Args:
        tries: Number of retry attempts
        backoff: Initial backoff delay in seconds
        exceptions: Tuple of exceptions to catch
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            delay = backoff
            for attempt in range(tries):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    if attempt == tries - 1:
                        logger.error(f"{func.__name__} failed after {tries} attempts: {e}")
                        raise
                    
                    logger.warning(f"{func.__name__} attempt {attempt + 1} failed: {e}. "
                                 f"Retrying in {delay:.1f}s...")
                    time.sleep(delay)
                    delay *= 2  # Exponential backoff
        return wrapper
    return decorator


class RateLimiter:
    """
    Simple rate limiter with sliding window.
    """
    
    def __init__(self, calls_per_minute: int = 5, calls_per_day: int = 500):
        """
        Initialize rate limiter.
        
        Args:
            calls_per_minute: Maximum calls per minute
            calls_per_day: Maximum calls per day
        """
        self.calls_per_minute = calls_per_minute
        self.calls_per_day = calls_per_day
        
        self._minute_calls = []
        self._day_calls = []
    
    def _clean_old_calls(self):
        """
        Remove old call timestamps outside the window.
        """
        now = time.time()
        minute_ago = now - 60
        day_ago = now - 86400
        
        self._minute_calls = [t for t in self._minute_calls if t > minute_ago]
        self._day_calls = [t for t in self._day_calls if t > day_ago]
    
    def wait_if_needed(self):
        """
        Wait if rate limit would be exceeded.
        """
        self._clean_old_calls()
        now = time.time()
        
        # Check per-minute limit
        if len(self._minute_calls) >= self.calls_per_minute:
            wait_time = 60 - (now - self._minute_calls[0])
            if wait_time > 0:
                logger.info(f"Rate limit: waiting {wait_time:.1f}s (per-minute limit)")
                time.sleep(wait_time)
                self._clean_old_calls()
        
        # Check per-day limit
        if len(self._day_calls) >= self.calls_per_day:
            wait_time = 86400 - (now - self._day_calls[0])
            if wait_time > 0:
                logger.warning(f"Rate limit: waiting {wait_time/3600:.1f}h (daily limit reached)")
                time.sleep(wait_time)
                self._clean_old_calls()
    
    def record_call(self):
        """
        Record a new API call.
        """
        now = time.time()
        self._minute_calls.append(now)
        self._day_calls.append(now)


class AlphaVantageProvider:
    """
    Alpha Vantage data provider with caching and rate limiting.
    """
    
    def __init__(self, 
                 api_key: Optional[str] = None,
                 cache_dir: Optional[Path] = None,
                 cache_ttl_hours: float = 1.0,
                 calls_per_minute: int = 5,
                 calls_per_day: int = 500,
                 timeout_sec: int = 30):
        """
        Initialize Alpha Vantage provider.
        
        Args:
            api_key: API key (reads from ALPHA_VANTAGE_API_KEY env if not provided)
            cache_dir: Cache directory path
            cache_ttl_hours: Cache time-to-live in hours
            calls_per_minute: Rate limit per minute
            calls_per_day: Rate limit per day
            timeout_sec: Request timeout in seconds
        """
        self.api_key = api_key or os.getenv('ALPHA_VANTAGE_API_KEY')
        if not self.api_key:
            logger.warning("Alpha Vantage API key not provided. Set ALPHA_VANTAGE_API_KEY env var.")
        
        self.base_url = 'https://www.alphavantage.co/query'
        self.cache_dir = Path(cache_dir or 'data/raw/cache')
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_ttl_hours = cache_ttl_hours
        self.timeout_sec = timeout_sec
        
        self.rate_limiter = RateLimiter(calls_per_minute, calls_per_day)
        
        logger.info(f"AlphaVantageProvider initialized (cache: {self.cache_dir}, "
                   f"TTL: {cache_ttl_hours}h)")
    
    def _get_cache_path(self, symbol: str, function: str) -> Path:
        """
        Get cache file path for symbol and function.
        
        Args:
            symbol: Stock symbol
            function: API function name
            
        Returns:
            Path to cache file
        """
        cache_key = f"{function}_{symbol}".lower()
        return self.cache_dir / f"{cache_key}.parquet"
    
    def _is_cache_valid(self, cache_path: Path) -> bool:
        """
        Check if cache file is still valid.
        
        Args:
            cache_path: Path to cache file
            
        Returns:
            True if cache is valid
        """
        if not cache_path.exists():
            return False
        
        cache_age_hours = (time.time() - cache_path.stat().st_mtime) / 3600
        return cache_age_hours < self.cache_ttl_hours
    
    @with_retry(tries=3, backoff=2.0, exceptions=(requests.RequestException,))
    def _api_call(self, params: Dict[str, str]) -> Dict[str, Any]:
        """
        Make API call with retry.
        
        Args:
            params: API parameters
            
        Returns:
            API response as dictionary
        """
        if not self.api_key:
            raise ValueError("API key not set. Cannot make API calls.")
        
        params['apikey'] = self.api_key
        
        # Rate limiting
        self.rate_limiter.wait_if_needed()
        
        logger.info(f"API call: {params.get('function')} for {params.get('symbol')}")
        
        response = requests.get(self.base_url, params=params, timeout=self.timeout_sec)
        response.raise_for_status()
        
        # Record call
        self.rate_limiter.record_call()
        
        data = response.json()
        
        # Check for API errors
        if 'Error Message' in 
            raise ValueError(f"API Error: {data['Error Message']}")
        if 'Note' in 
            raise ValueError(f"API Rate Limit: {data['Note']}")
        
        return data
    
    def fetch_daily(self, 
                   symbol: str, 
                   outputsize: str = 'full',
                   use_cache: bool = True) -> pd.DataFrame:
        """
        Fetch daily time series data.
        
        Args:
            symbol: Stock symbol
            outputsize: 'compact' (100 points) or 'full' (20+ years)
            use_cache: Whether to use cached data if available
            
        Returns:
            DataFrame with daily prices
        """
        cache_path = self._get_cache_path(symbol, 'TIME_SERIES_DAILY')
        
        # Check cache
        if use_cache and self._is_cache_valid(cache_path):
            logger.info(f"Using cached data for {symbol}")
            return pd.read_parquet(cache_path)
        
        # Fetch from API
        params = {
            'function': 'TIME_SERIES_DAILY',
            'symbol': symbol,
            'outputsize': outputsize,
            'datatype': 'json'
        }
        
        data = self._api_call(params)
        
        # Parse response
        time_series = data.get('Time Series (Daily)', {})
        if not time_series:
            raise ValueError(f"No data returned for {symbol}")
        
        # Convert to DataFrame
        df = pd.DataFrame.from_dict(time_series, orient='index')
        df.index = pd.to_datetime(df.index)
        df = df.sort_index()
        
        # Rename columns
        df.columns = ['open', 'high', 'low', 'close', 'volume']
        
        # Convert types
        for col in ['open', 'high', 'low', 'close']:
            df[col] = df[col].astype(float)
        df['volume'] = df['volume'].astype(int)
        
        # Add timestamp column
        df['timestamp'] = df.index
        df = df.reset_index(drop=True)
        
        # Cache
        df.to_parquet(cache_path, index=False)
        logger.info(f"Cached {len(df)} rows for {symbol}")
        
        return df
    
    def fetch_intraday(self, 
                      symbol: str, 
                      interval: str = '60min',
                      outputsize: str = 'full',
                      use_cache: bool = True) -> pd.DataFrame:
        """
        Fetch intraday time series data.
        
        Args:
            symbol: Stock symbol
            interval: '1min', '5min', '15min', '30min', '60min'
            outputsize: 'compact' or 'full'
            use_cache: Whether to use cached data if available
            
        Returns:
            DataFrame with intraday prices
        """
        cache_path = self._get_cache_path(symbol, f'TIME_SERIES_INTRADAY_{interval}')
        
        # Check cache
        if use_cache and self._is_cache_valid(cache_path):
            logger.info(f"Using cached intraday data for {symbol}")
            return pd.read_parquet(cache_path)
        
        # Fetch from API
        params = {
            'function': 'TIME_SERIES_INTRADAY',
            'symbol': symbol,
            'interval': interval,
            'outputsize': outputsize,
            'datatype': 'json'
        }
        
        data = self._api_call(params)
        
        # Parse response
        time_series_key = f'Time Series ({interval})'
        time_series = data.get(time_series_key, {})
        if not time_series:
            raise ValueError(f"No intraday data returned for {symbol}")
        
        # Convert to DataFrame
        df = pd.DataFrame.from_dict(time_series, orient='index')
        df.index = pd.to_datetime(df.index)
        df = df.sort_index()
        
        # Rename columns
        df.columns = ['open', 'high', 'low', 'close', 'volume']
        
        # Convert types
        for col in ['open', 'high', 'low', 'close']:
            df[col] = df[col].astype(float)
        df['volume'] = df['volume'].astype(int)
        
        # Add timestamp column
        df['timestamp'] = df.index
        df = df.reset_index(drop=True)
        
        # Cache
        df.to_parquet(cache_path, index=False)
        logger.info(f"Cached {len(df)} intraday rows for {symbol}")
        
        return df
    
    def clear_cache(self, symbol: Optional[str] = None):
        """
        Clear cached data.
        
        Args:
            symbol: If provided, clear only this symbol. Otherwise clear all.
        """
        if symbol:
            pattern = f"*_{symbol.lower()}.parquet"
        else:
            pattern = "*.parquet"
        
        files = list(self.cache_dir.glob(pattern))
        for file in files:
            file.unlink()
            logger.info(f"Deleted cache: {file.name}")
        
        logger.info(f"Cleared {len(files)} cache files")


class DataProviderManager:
    """
    Manager for multiple data providers with fallback.
    """
    
    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize data provider manager.
        
        Args:
            config: Configuration dictionary (from ConfigLoader)
        """
        self.config = config or {}
        self.providers = {}
        
        # Initialize Alpha Vantage if configured
        av_config = self.config.get('providers', {}).get('alpha_vantage', {})
        if av_config.get('enabled', True):
            self.providers['alpha_vantage'] = AlphaVantageProvider(
                cache_dir=av_config.get('cache', {}).get('directory'),
                cache_ttl_hours=av_config.get('cache', {}).get('ttl_hours', 1.0),
                calls_per_minute=av_config.get('rate_limit', {}).get('calls_per_minute', 5),
                calls_per_day=av_config.get('rate_limit', {}).get('calls_per_day', 500),
                timeout_sec=av_config.get('rate_limit', {}).get('timeout_sec', 30)
            )
        
        logger.info(f"DataProviderManager initialized with {len(self.providers)} providers")
    
    def fetch_daily(self, symbol: str, provider: str = 'alpha_vantage', **kwargs) -> pd.DataFrame:
        """
        Fetch daily data from specified provider.
        
        Args:
            symbol: Stock symbol
            provider: Provider name
            **kwargs: Additional arguments for provider
            
        Returns:
            DataFrame with daily prices
        """
        if provider not in self.providers:
            raise ValueError(f"Provider not available: {provider}")
        
        return self.providers[provider].fetch_daily(symbol, **kwargs)
    
    def fetch_intraday(self, symbol: str, provider: str = 'alpha_vantage', **kwargs) -> pd.DataFrame:
        """
        Fetch intraday data from specified provider.
        
        Args:
            symbol: Stock symbol
            provider: Provider name
            **kwargs: Additional arguments for provider
            
        Returns:
            DataFrame with intraday prices
        """
        if provider not in self.providers:
            raise ValueError(f"Provider not available: {provider}")
        
        return self.providers[provider].fetch_intraday(symbol, **kwargs)
