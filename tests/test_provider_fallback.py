"""
Test suite for DataProviderManager fallback chain logic.

Tests:
- Automatic failover on rate limits
- Error classification and handling
- Provider health tracking
- Failover history recording
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
import pandas as pd

# Import the module to test
import sys
from pathlib import Path

# Add src to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root / "src"))

from option_analysis.data_providers import DataProviderManager


@pytest.fixture
def mock_providers():
    """Create mock provider instances."""
    polygon_provider = Mock()
    polygon_provider.fetch = Mock()
    
    alpha_vantage_provider = Mock()
    alpha_vantage_provider.fetch = Mock()
    
    yahoo_finance_provider = Mock()
    yahoo_finance_provider.fetch = Mock()
    
    return {
        'polygon': polygon_provider,
        'alpha_vantage': alpha_vantage_provider,
        'yahoo_finance': yahoo_finance_provider
    }


@pytest.fixture
def sample_dataframe():
    """Create a sample DataFrame for successful fetches."""
    dates = pd.date_range(start='2024-01-01', end='2024-01-10', freq='D')
    return pd.DataFrame({
        'timestamp': dates,
        'open': [100.0] * len(dates),
        'high': [105.0] * len(dates),
        'low': [95.0] * len(dates),
        'close': [102.0] * len(dates),
        'volume': [1000000] * len(dates)
    })


def test_provider_fallback_chain(mock_providers, sample_dataframe):
    """Test fallback works correctly with simulated failures."""
    start = datetime(2024, 1, 1)
    end = datetime(2024, 1, 10)
    
    # Create manager with mocked providers
    with patch('option_analysis.data_providers.POLYGON_AVAILABLE', True):
        with patch('option_analysis.data_providers.YFINANCE_AVAILABLE', True):
            # Initialize manager
            manager = DataProviderManager(
                polygon_key="test_polygon_key",
                alpha_vantage_key="test_av_key"
            )
            
            # Replace providers with mocks
            manager.providers = mock_providers
            manager.provider_priority = ['polygon', 'alpha_vantage', 'yahoo_finance']
            manager.current_provider = 'polygon'
            
            # Simulate Polygon rate limit
            mock_providers['polygon'].fetch.side_effect = RuntimeError("429 Rate Limit Exceeded")
            
            # Alpha Vantage succeeds
            mock_providers['alpha_vantage'].fetch.return_value = sample_dataframe
            
            # Fetch should failover to Alpha Vantage
            df = manager.fetch('AAPL', start, end, '1d')
            
            # Assertions
            assert df is not None
            assert len(df) == len(sample_dataframe)
            assert manager.current_provider == 'alpha_vantage'
            assert len(manager.failover_history) > 0
            assert manager.failover_history[-1]['reason'] == 'rate_limit'
            assert manager.failover_history[-1]['from_provider'] == 'polygon'
            
            # Verify Polygon was marked as failed
            assert manager.failed_attempts.get('polygon', 0) > 0


def test_provider_fallback_timeout(mock_providers, sample_dataframe):
    """Test failover on timeout errors."""
    start = datetime(2024, 1, 1)
    end = datetime(2024, 1, 10)
    
    with patch('option_analysis.data_providers.POLYGON_AVAILABLE', True):
        with patch('option_analysis.data_providers.YFINANCE_AVAILABLE', True):
            manager = DataProviderManager(
                polygon_key="test_polygon_key",
                alpha_vantage_key="test_av_key"
            )
            
            manager.providers = mock_providers
            manager.provider_priority = ['polygon', 'alpha_vantage', 'yahoo_finance']
            
            # Simulate timeout
            mock_providers['polygon'].fetch.side_effect = TimeoutError("Connection timeout")
            mock_providers['alpha_vantage'].fetch.return_value = sample_dataframe
            
            df = manager.fetch('AAPL', start, end, '1d')
            
            assert df is not None
            assert manager.current_provider == 'alpha_vantage'
            assert any(event['reason'] == 'timeout' for event in manager.failover_history)


def test_provider_all_fail(mock_providers):
    """Test behavior when all providers fail."""
    start = datetime(2024, 1, 1)
    end = datetime(2024, 1, 10)
    
    with patch('option_analysis.data_providers.POLYGON_AVAILABLE', True):
        with patch('option_analysis.data_providers.YFINANCE_AVAILABLE', True):
            manager = DataProviderManager(
                polygon_key="test_polygon_key",
                alpha_vantage_key="test_av_key"
            )
            
            manager.providers = mock_providers
            manager.provider_priority = ['polygon', 'alpha_vantage', 'yahoo_finance']
            
            # All providers fail
            for provider in mock_providers.values():
                provider.fetch.side_effect = RuntimeError("API Error")
            
            # Should raise RuntimeError
            with pytest.raises(RuntimeError) as exc_info:
                manager.fetch('AAPL', start, end, '1d')
            
            assert "ALL PROVIDERS FAILED" in str(exc_info.value)
            assert all(manager.provider_health[p]['status'] == 'down' 
                      for p in manager.provider_priority if p in manager.providers)


def test_provider_health_tracking(mock_providers, sample_dataframe):
    """Test provider health degradation tracking."""
    start = datetime(2024, 1, 1)
    end = datetime(2024, 1, 10)
    
    with patch('option_analysis.data_providers.POLYGON_AVAILABLE', True):
        with patch('option_analysis.data_providers.YFINANCE_AVAILABLE', True):
            manager = DataProviderManager(
                polygon_key="test_polygon_key",
                alpha_vantage_key="test_av_key"
            )
            
            manager.providers = mock_providers
            manager.provider_priority = ['polygon', 'alpha_vantage', 'yahoo_finance']
            
            # Make Polygon fail 3 times
            mock_providers['polygon'].fetch.side_effect = RuntimeError("Error")
            mock_providers['alpha_vantage'].fetch.return_value = sample_dataframe
            
            for _ in range(3):
                try:
                    manager.fetch('AAPL', start, end, '1d')
                except RuntimeError:
                    pass
            
            # Check health status
            status = manager.get_provider_status()
            assert status['provider_health']['polygon']['status'] in ['degraded', 'down']
            assert status['provider_health']['polygon']['consecutive_failures'] >= 3


def test_provider_specific_request(mock_providers, sample_dataframe):
    """Test requesting a specific provider."""
    start = datetime(2024, 1, 1)
    end = datetime(2024, 1, 10)
    
    with patch('option_analysis.data_providers.POLYGON_AVAILABLE', True):
        with patch('option_analysis.data_providers.YFINANCE_AVAILABLE', True):
            manager = DataProviderManager(
                polygon_key="test_polygon_key",
                alpha_vantage_key="test_av_key"
            )
            
            manager.providers = mock_providers
            manager.provider_priority = ['polygon', 'alpha_vantage', 'yahoo_finance']
            
            # Request specific provider
            mock_providers['yahoo_finance'].fetch.return_value = sample_dataframe
            
            df = manager.fetch('AAPL', start, end, '1d', provider='yahoo_finance')
            
            assert df is not None
            # Should not have failover history since we requested specific provider
            # (failover only happens in automatic mode)


def test_provider_reset_health(mock_providers):
    """Test resetting provider health."""
    with patch('option_analysis.data_providers.POLYGON_AVAILABLE', True):
        with patch('option_analysis.data_providers.YFINANCE_AVAILABLE', True):
            manager = DataProviderManager(
                polygon_key="test_polygon_key",
                alpha_vantage_key="test_av_key"
            )
            
            manager.providers = mock_providers
            manager.provider_priority = ['polygon', 'alpha_vantage', 'yahoo_finance']
            
            # Simulate failures
            manager.failed_attempts['polygon'] = 5
            
            # Reset health for polygon
            manager.reset_provider_health('polygon')
            
            assert manager.failed_attempts['polygon'] == 0
            assert manager.provider_health['polygon']['status'] == 'healthy'
            
            # Reset all providers
            manager.failed_attempts['alpha_vantage'] = 3
            manager.reset_provider_health()
            
            assert all(manager.failed_attempts[p] == 0 for p in manager.providers)


def test_provider_status_comprehensive(mock_providers):
    """Test comprehensive provider status reporting."""
    with patch('option_analysis.data_providers.POLYGON_AVAILABLE', True):
        with patch('option_analysis.data_providers.YFINANCE_AVAILABLE', True):
            manager = DataProviderManager(
                polygon_key="test_polygon_key",
                alpha_vantage_key="test_av_key"
            )
            
            manager.providers = mock_providers
            manager.provider_priority = ['polygon', 'alpha_vantage', 'yahoo_finance']
            
            # Set up some state
            manager.current_provider = 'polygon'
            manager.failed_attempts['polygon'] = 2
            manager.failed_attempts['alpha_vantage'] = 0
            
            status = manager.get_provider_status()
            
            assert 'current' in status
            assert 'available_providers' in status
            assert 'failed_attempts' in status
            assert 'failover_history' in status
            assert 'provider_health' in status
            
            # Check health scoring
            assert status['provider_health']['polygon']['status'] == 'unstable'
            assert status['provider_health']['alpha_vantage']['status'] == 'healthy'


def test_empty_response_handling(mock_providers):
    """Test handling of empty DataFrame responses."""
    start = datetime(2024, 1, 1)
    end = datetime(2024, 1, 10)
    
    with patch('option_analysis.data_providers.POLYGON_AVAILABLE', True):
        with patch('option_analysis.data_providers.YFINANCE_AVAILABLE', True):
            manager = DataProviderManager(
                polygon_key="test_polygon_key",
                alpha_vantage_key="test_av_key"
            )
            
            manager.providers = mock_providers
            manager.provider_priority = ['polygon', 'alpha_vantage', 'yahoo_finance']
            
            # Polygon returns empty DataFrame
            mock_providers['polygon'].fetch.return_value = pd.DataFrame()
            
            # Alpha Vantage returns valid data
            sample_df = pd.DataFrame({
                'timestamp': pd.date_range(start='2024-01-01', periods=5, freq='D'),
                'open': [100.0] * 5,
                'high': [105.0] * 5,
                'low': [95.0] * 5,
                'close': [102.0] * 5,
                'volume': [1000000] * 5
            })
            mock_providers['alpha_vantage'].fetch.return_value = sample_df
            
            # Should failover due to empty response
            df = manager.fetch('AAPL', start, end, '1d')
            
            assert df is not None
            assert len(df) > 0
            assert manager.current_provider == 'alpha_vantage'


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

