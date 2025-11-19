#!/usr/bin/env python3
"""Unit tests for ES-Conditional ARIMA-GARCH system"""

import logging
import pandas as pd
import numpy as np
import sys

from core.volatility_models.es_conditional_arima_garch import ESConditionalARIMAGARCH
from core.data_providers.futures_data_handler import FuturesDataHandler

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def test_futures_data_handler():
    """Test futures data alignment"""
    logger.info('[TEST] Testing FuturesDataHandler...')
    
    handler = FuturesDataHandler()
    es_data = handler.fetch_es_historical(days=60)
    stock_data = handler.fetch_stock_historical('CRWD', days=60)
    
    assert es_data is not None, 'ES data fetch failed'
    assert stock_data is not None, 'Stock data fetch failed'
    
    es_aligned, stock_aligned, info = handler.align_es_stock_data(es_data, stock_data)
    
    assert es_aligned is not None, 'ES alignment failed'
    assert stock_aligned is not None, 'Stock alignment failed'
    assert len(es_aligned) > 0, 'ES alignment produced empty data'
    assert len(stock_aligned) > 0, 'Stock alignment produced empty data'
    assert len(es_aligned) == len(stock_aligned), 'ES and stock not aligned'
    
    logger.info('[TEST] ✅ FuturesDataHandler passed')
    return True


def test_es_conditional_arima_garch():
    """Test ARIMA-GARCH inference"""
    logger.info('[TEST] Testing ESConditionalARIMAGARCH...')
    
    predictor = ESConditionalARIMAGARCH(stock_symbol='CRWD')
    stock_ret, es_ret = predictor.fetch_data(days=120)
    
    assert stock_ret is not None, 'Stock returns fetch failed'
    assert es_ret is not None, 'ES returns fetch failed'
    
    fit_result = predictor.fit(stock_ret, es_ret)
    assert fit_result, 'Model fit failed'
    
    # Test forecast
    es_forecast_returns = np.random.normal(0, 0.01, 5)
    forecast = predictor.forecast_with_es(es_forecast_returns, steps=5)
    
    assert forecast is not None, 'Forecast failed'
    assert 'forecast_prices' in forecast, 'Missing forecast_prices'
    assert len(forecast['forecast_prices']) == 5, 'Wrong forecast length'
    
    logger.info('[TEST] ✅ ESConditionalARIMAGARCH passed')
    return True


def test_es_impact_analysis():
    """Test ES impact quantification"""
    logger.info('[TEST] Testing ES impact analysis...')
    
    predictor = ESConditionalARIMAGARCH(stock_symbol='CRWD')
    stock_ret, es_ret = predictor.fetch_data(days=120)
    predictor.fit(stock_ret, es_ret)
    
    impact = predictor.analyze_es_impact()
    
    assert impact is not None, 'Impact analysis failed'
    assert 'correlation' in impact, 'Missing correlation'
    assert 'regression_slope' in impact, 'Missing regression_slope'
    assert 'r_squared' in impact, 'Missing r_squared'
    
    logger.info(f'[TEST] ES Impact: Correlation={impact["correlation"]:.3f}, R²={impact["r_squared"]:.3f}')
    logger.info('[TEST] ✅ ES impact analysis passed')
    return True


def run_all_tests():
    """Run complete test suite"""
    logger.info('[SUITE] Running ES-ARIMA-GARCH test suite...')
    
    tests = [
        test_futures_data_handler,
        test_es_conditional_arima_garch,
        test_es_impact_analysis
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            logger.error(f'[SUITE] {test.__name__} failed: {e}')
            import traceback
            logger.error(traceback.format_exc())
            failed += 1
    
    logger.info(f'[SUITE] Results: {passed} passed, {failed} failed')
    
    return failed == 0


if __name__ == '__main__':
    success = run_all_tests()
    sys.exit(0 if success else 1)

