"""Configuration objects and utilities for the option analysis platform."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Try to import secure secrets (may not be available in all contexts)
try:
    from main_production_system.core.secure_secrets import (
        get_polygon_key,
        get_alpha_vantage_key,
        get_finnhub_key
    )
    SECURE_SECRETS_AVAILABLE = True
except ImportError:
    SECURE_SECRETS_AVAILABLE = False


@dataclass(slots=True)
class AppConfig:
    """Container for application-wide configuration options."""

    data_dir: Path = Path("data")
    feature_cache_dir: Path = Path("data/cache")
    model_dir: Path = Path("models")
    config_path: Optional[Path] = None
    random_state: int = 42

    def ensure_directories(self) -> None:
        """Create required directories if they do not exist."""
        for directory in (self.data_dir, self.feature_cache_dir, self.model_dir):
            directory.mkdir(parents=True, exist_ok=True)


# ============================================================================
# DATA PROVIDER CONFIGURATION
# ============================================================================

class _DataProviderConfigMeta(type):
    """Metaclass to provide dynamic class attribute access for API keys."""
    def __getattribute__(cls, name):
        if name == 'POLYGON_KEY':
            return cls.get_polygon_key()
        elif name == 'ALPHA_VANTAGE_KEY':
            return cls.get_alpha_vantage_key()
        return super().__getattribute__(name)


class DataProviderConfig(metaclass=_DataProviderConfigMeta):
    """
    Configuration for data providers and API keys.
    
    NEW Priority Order:
    1. Polygon.io (Primary) - 5 calls/min, 2 years history
    2. Alpha Vantage (Secondary) - 5 calls/min, 500/day, 20+ years
    3. Yahoo Finance (Unlimited Fallback) - No API key, no limits! 🎉
    
    API Keys are loaded securely from:
    1. Streamlit secrets (st.secrets) - recommended for Streamlit apps
    2. Environment variables - for scripts and non-Streamlit contexts
    
    Never hardcode API keys in source code!
    
    Environment Variables:
    - POLYGON_API_KEY: Polygon.io API key (primary)
    - ALPHA_VANTAGE_API_KEY: Alpha Vantage API key (secondary)
    - FINNHUB_API_KEY: Finnhub API key (optional)
    - No key needed for Yahoo Finance!
    """
    
    @classmethod
    def _get_polygon_key(cls) -> Optional[str]:
        """Get Polygon API key securely from st.secrets or environment."""
        if SECURE_SECRETS_AVAILABLE:
            return get_polygon_key()
        return os.getenv('POLYGON_API_KEY')
    
    @classmethod
    def _get_alpha_vantage_key(cls) -> Optional[str]:
        """Get Alpha Vantage API key securely from st.secrets or environment."""
        if SECURE_SECRETS_AVAILABLE:
            return get_alpha_vantage_key()
        return os.getenv('ALPHA_VANTAGE_API_KEY', '')
    
    @classmethod
    def _get_finnhub_key(cls) -> Optional[str]:
        """Get Finnhub API key securely from st.secrets or environment."""
        if SECURE_SECRETS_AVAILABLE:
            return get_finnhub_key()
        return os.getenv('FINNHUB_API_KEY', '')
    
    # API Keys (loaded dynamically via class methods - no hardcoded defaults!)
    # Use get_polygon_key() and get_alpha_vantage_key() to access keys
    
    @classmethod
    def get_polygon_key(cls) -> Optional[str]:
        """Get Polygon API key securely."""
        return cls._get_polygon_key()
    
    @classmethod
    def get_alpha_vantage_key(cls) -> Optional[str]:
        """Get Alpha Vantage API key securely."""
        return cls._get_alpha_vantage_key()
    
    # For backward compatibility - class attributes accessed dynamically
    # Use get_polygon_key() and get_alpha_vantage_key() for new code
    
    # Yahoo Finance needs no API key!
    
    # Rate Limiting
    POLYGON_CALLS_PER_MIN = 5
    ALPHA_VANTAGE_CALLS_PER_MIN = 5
    ALPHA_VANTAGE_CALLS_PER_DAY = 500
    # Yahoo Finance: No rate limits for reasonable use
    
    # Provider Preferences (NEW ORDER)
    DEFAULT_PROVIDER = 'polygon'  # Polygon is now primary!
    FALLBACK_PROVIDERS = ['alpha_vantage', 'yahoo_finance']  # Fallback chain
    AUTO_FALLBACK = True
    
    # Cache Settings
    CACHE_DIR = Path('./data/cache')
    CACHE_EXPIRY_HOURS = 24
    
    @classmethod
    def validate(cls) -> bool:
        """
        Validate configuration.
        
        Note: Yahoo Finance is always available as fallback (no API key needed).
        """
        has_polygon = bool(cls.get_polygon_key())
        has_alpha = bool(cls.get_alpha_vantage_key())
        
        if not (has_polygon or has_alpha):
            # Yahoo Finance will work as fallback even without API keys
            import warnings
            warnings.warn(
                "No API keys configured. Using Yahoo Finance as fallback.\n"
                "For better performance, configure:\n"
                "  POLYGON_API_KEY (recommended): https://polygon.io/\n"
                "  ALPHA_VANTAGE_API_KEY: https://www.alphavantage.co/support/#api-key"
            )
        
        return True
    
    @classmethod
    def get_status(cls) -> dict:
        """Get provider configuration status."""
        return {
            'polygon_configured': bool(cls.get_polygon_key()),
            'alpha_vantage_configured': bool(cls.get_alpha_vantage_key()),
            'yahoo_finance_configured': True,  # Always available!
            'default_provider': cls.DEFAULT_PROVIDER,
            'auto_fallback': cls.AUTO_FALLBACK,
            'rate_limits': {
                'polygon': f"{cls.POLYGON_CALLS_PER_MIN}/min, 2 years history",
                'alpha_vantage': f"{cls.ALPHA_VANTAGE_CALLS_PER_MIN}/min, {cls.ALPHA_VANTAGE_CALLS_PER_DAY}/day",
                'yahoo_finance': "No limits (reasonable use)"
            }
        }



# Ensure cache directory exists
DataProviderConfig.CACHE_DIR.mkdir(parents=True, exist_ok=True)
