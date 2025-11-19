"""
ES Data Fetcher Utility - Simplified interface for dashboard display.

Provides easy-to-use function to fetch ES futures data and calculate metrics.
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, Optional

from core.data_providers.futures_data_handler import FuturesDataHandler

logger = logging.getLogger(__name__)


def fetch_es_futures(days=30) -> Dict:
    """
    Fetch ES futures data and calculate metrics for dashboard display.
    
    Args:
        days: Number of days of historical data to fetch
        
    Returns:
        Dict: ES context with price, trend, volatility, momentum, etc.
    """
    try:
        handler = FuturesDataHandler()
        
        # Fetch ES data
        es_data = handler.fetch_es_historical(days=days)
        
        if es_data is None or es_data.empty:
            logger.error('[ES-FETCHER] Failed to fetch ES data')
            return {
                'es_price': None,
                'es_trend': 'UNKNOWN',
                'es_momentum': 0.0,
                'es_volatility': 0.0,
                'error': 'Failed to fetch ES data'
            }
        
        # Calculate metrics
        es_prices = es_data['Close']
        current_price = es_prices.iloc[-1]
        
        # Calculate returns
        returns = np.log(es_prices / es_prices.shift(1)).dropna()
        
        # Trend (last 5 days momentum)
        recent_returns = returns.iloc[-5:] if len(returns) >= 5 else returns
        momentum = recent_returns.mean()
        
        # Volatility (20-day rolling if available, else overall)
        if len(returns) >= 20:
            volatility = returns.iloc[-20:].std()
        else:
            volatility = returns.std()
        
        # Determine trend direction
        if momentum > 0.001:
            trend = 'UP'
        elif momentum < -0.001:
            trend = 'DOWN'
        else:
            trend = 'NEUTRAL'
        
        result = {
            'es_price': float(current_price),
            'es_trend': trend,
            'es_momentum': float(momentum),
            'es_volatility': float(volatility),
            'es_returns': returns.tolist()[-10:] if len(returns) >= 10 else returns.tolist(),
            'error': None
        }
        
        logger.info(f'[ES-FETCHER] ES Price: ${current_price:.2f}, Trend: {trend}, Momentum: {momentum*100:.2f}%')
        
        return result
        
    except Exception as e:
        logger.error(f'[ES-FETCHER] Error fetching ES data: {e}')
        import traceback
        logger.error(traceback.format_exc())
        return {
            'es_price': None,
            'es_trend': 'UNKNOWN',
            'es_momentum': 0.0,
            'es_volatility': 0.0,
            'error': str(e)
        }

