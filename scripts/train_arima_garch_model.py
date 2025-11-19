#!/usr/bin/env python3
"""
Training script for ES-Conditional ARIMA-GARCH models
Trains individual stocks + ES market regime model

Usage:
    python3 scripts/train_arima_garch_model.py CRWD AAPL SPY
"""

import sys
import os
import logging
import pickle
import numpy as np
from datetime import datetime
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def train_models(symbols=['CRWD', 'AAPL', 'SPY']):
    """Train ARIMA-GARCH for stocks + ES market regime."""
    models_dir = Path('main_production_system/models')
    models_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        from core.volatility_models.es_conditional_arima_garch import ESConditionalARIMAGARCH
        from core.data_providers.futures_data_handler import FuturesDataHandler
        from main_production_system.dashboard.core.data_pipeline import load_and_engineer
    except ImportError as e:
        logger.error(f"Failed to import required modules: {e}")
        return
    
    futures_handler = FuturesDataHandler()
    
    # Train individual stocks
    for symbol in symbols:
        logger.info(f'\n🚀 Training {symbol} ARIMA-GARCH...')
        try:
            # Fetch stock and ES data
            stock_data = futures_handler.fetch_stock_historical(symbol=symbol, days=365)
            es_data = futures_handler.fetch_es_historical(days=365)
            
            if stock_data is None or stock_data.empty:
                logger.warning(f'Insufficient data for {symbol}: stock data not available')
                continue
            
            if es_data is None or es_data.empty:
                logger.warning(f'ES data not available for {symbol}')
                continue
            
            # Align data
            es_prices, stock_prices, alignment_info = futures_handler.align_es_stock_data(es_data, stock_data)
            
            if es_prices is None or stock_prices is None:
                logger.warning(f'Data alignment failed for {symbol}')
                continue
            
            # Calculate returns
            es_returns, stock_returns, correlation = futures_handler.calculate_returns_aligned(es_prices, stock_prices)
            
            if es_returns is None or stock_returns is None:
                logger.warning(f'Returns calculation failed for {symbol}')
                continue
            
            if len(stock_returns) < 252:
                logger.warning(f'Insufficient data for {symbol}: {len(stock_returns)} rows (need 252+)')
                continue
            
            # Train ES-Conditional ARIMA-GARCH
            trainer = ESConditionalARIMAGARCH(stock_symbol=symbol, arima_order=(1,1,1), garch_order=(1,1))
            trainer.fetch_data(days=365)
            
            # Fit the model
            success = trainer.fit(stock_returns, es_returns)
            
            if not success:
                logger.error(f'Model fitting failed for {symbol}')
                continue
            
            # Store last price for forecasting
            trainer.last_stock_price = stock_prices.iloc[-1] if hasattr(stock_prices, 'iloc') else stock_prices[-1]
            
            # Calculate test metrics on holdout
            test_size = min(60, len(stock_returns) // 4)
            if test_size > 0:
                train_returns = stock_returns.iloc[:-test_size]
                test_returns = stock_returns.iloc[-test_size:]
                train_es = es_returns.iloc[:-test_size]
                test_es = es_returns.iloc[-test_size:]
                
                # Re-fit on training data
                trainer.fit(train_returns, train_es)
                
                # Forecast on test
                forecast = trainer.forecast_with_es(test_es.values, steps=len(test_es))
                
                if forecast:
                    actual = test_returns.values
                    predicted = np.array(forecast['forecast_returns'])
                    
                    if len(actual) == len(predicted):
                        rmse = np.sqrt(np.mean((actual - predicted) ** 2))
                        mae = np.mean(np.abs(actual - predicted))
                        results = {'rmse': rmse, 'mae': mae, 'correlation': correlation}
                    else:
                        results = {'rmse': None, 'mae': None, 'correlation': correlation}
                else:
                    results = {'rmse': None, 'mae': None, 'correlation': correlation}
            else:
                results = {'rmse': None, 'mae': None, 'correlation': correlation}
            
            # Save model
            model_path = models_dir / f'arima_garch_{symbol}_trained.pkl'
            with open(model_path, 'wb') as f:
                pickle.dump({
                    'model': trainer,
                    'results': results,
                    'trained_at': datetime.now(),
                    'symbol': symbol
                }, f)
            
            logger.info(f'✅ {symbol} trained: RMSE={results.get("rmse", "N/A"):.4f if results.get("rmse") else "N/A"}, Correlation={correlation:.3f}')
        
        except Exception as e:
            logger.error(f'❌ {symbol} failed: {e}', exc_info=True)
    
    # Train ES market regime (global proxy)
    logger.info('\n🚀 Training ES market regime GARCH...')
    try:
        es_data = futures_handler.fetch_es_historical(days=365)
        
        if es_data is None or es_data.empty:
            logger.warning(f'Insufficient ES data: {len(es_data) if es_data is not None else 0} rows')
        else:
            # Calculate ES returns
            es_returns = np.log(es_data['Close'] / es_data['Close'].shift(1)).dropna()
            
            if len(es_returns) < 252:
                logger.warning(f'Insufficient ES data: {len(es_returns)} rows')
            else:
                # Train ES model (using ES as both stock and ES for market regime)
                es_trainer = ESConditionalARIMAGARCH(stock_symbol='ES', arima_order=(1,1,1), garch_order=(1,1))
                es_trainer.es_data = es_data
                es_trainer.stock_data = es_data  # Use ES as both
                
                # Fit with ES returns as both stock and ES (market regime model)
                success = es_trainer.fit(es_returns, es_returns)
                
                if success:
                    es_trainer.last_stock_price = es_data['Close'].iloc[-1] if hasattr(es_data['Close'], 'iloc') else es_data['Close'].values[-1]
                    
                    # Calculate test metrics
                    test_size = min(60, len(es_returns) // 4)
                    if test_size > 0:
                        train_returns = es_returns.iloc[:-test_size]
                        test_returns = es_returns.iloc[-test_size:]
                        
                        es_trainer.fit(train_returns, train_returns)
                        forecast = es_trainer.forecast_with_es(test_returns.values, steps=len(test_returns))
                        
                        if forecast:
                            actual = test_returns.values
                            predicted = np.array(forecast['forecast_returns'])
                            
                            if len(actual) == len(predicted):
                                rmse = np.sqrt(np.mean((actual - predicted) ** 2))
                                mae = np.mean(np.abs(actual - predicted))
                                es_results = {'rmse': rmse, 'mae': mae}
                            else:
                                es_results = {'rmse': None, 'mae': None}
                        else:
                            es_results = {'rmse': None, 'mae': None}
                    else:
                        es_results = {'rmse': None, 'mae': None}
                    
                    # Save ES model
                    es_path = models_dir / 'market_regime_garch.pkl'
                    with open(es_path, 'wb') as f:
                        pickle.dump({
                            'model': es_trainer,
                            'results': es_results,
                            'trained_at': datetime.now(),
                            'symbol': 'ES'
                        }, f)
                    
                    logger.info(f'✅ ES market regime trained: RMSE={es_results.get("rmse", "N/A"):.4f if es_results.get("rmse") else "N/A"}')
                else:
                    logger.error('❌ ES model fitting failed')
    except Exception as e:
        logger.error(f'❌ ES training failed: {e}', exc_info=True)
    
    logger.info('\n🎉 ARIMA-GARCH training complete (stocks + ES market proxy)!')

if __name__ == '__main__':
    symbols = sys.argv[1:] if len(sys.argv) > 1 else ['CRWD']
    train_models(symbols)
