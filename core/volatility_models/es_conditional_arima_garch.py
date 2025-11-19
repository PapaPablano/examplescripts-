"""
ES-Conditional ARIMA-GARCH model for inference.

ARIMA-GARCH model with ES futures as exogenous variable

Theory:
├─ Stock returns = Market current (ES) + Stock-specific dynamics
├─ ES is exogenous (forecasting variable)
├─ ARIMA predicts stock conditioned on ES
└─ GARCH captures residual volatility
"""

import numpy as np
import pandas as pd
import logging
from statsmodels.tsa.arima.model import ARIMA
from arch import arch_model
from scipy.stats import linregress
from typing import Dict, Optional, Tuple

from core.data_providers.futures_data_handler import FuturesDataHandler

logger = logging.getLogger(__name__)


class ESConditionalARIMAGARCH:
    """
    ARIMA-GARCH model with ES futures as exogenous variable
    
    Theory:
    ├─ Stock returns = Market current (ES) + Stock-specific dynamics
    ├─ ES is exogenous (forecasting variable)
    ├─ ARIMA predicts stock conditioned on ES
    └─ GARCH captures residual volatility
    """
    
    def __init__(self, stock_symbol='CRWD', arima_order=(1,1,1), garch_order=(1,1)):
        """
        Initialize ES-Conditional ARIMA-GARCH model
        
        Args:
            stock_symbol: Stock ticker symbol
            arima_order: ARIMA order (p,d,q)
            garch_order: GARCH order (p,q)
        """
        self.stock_symbol = stock_symbol
        self.arima_order = arima_order
        self.garch_order = garch_order
        self.arima_model = None
        self.garch_model = None
        self.arima_results = None
        self.garch_results = None
        self.es_data = None
        self.stock_data = None
        self.correlation_with_es = None
        self.last_stock_price = None
        self.futures_handler = FuturesDataHandler()
        
    def fetch_data(self, days=252):
        """
        Fetch stock and ES futures data with proper alignment
        
        Args:
            days: Number of days of historical data
            
        Returns:
            Tuple: Stock returns, ES returns, or (None, None) on failure
        """
        try:
            logger.info(f'[ES-ARIMA-GARCH] Fetching {days} days of data...')
            
            # Fetch stock
            stock_data = self.futures_handler.fetch_stock_historical(self.stock_symbol, days=days)
            if stock_data is None or stock_data.empty:
                logger.error(f'[ES-ARIMA-GARCH] Failed to fetch stock data for {self.stock_symbol}')
                return None, None
            
            # Fetch ES
            es_data = self.futures_handler.fetch_es_historical(days=days)
            if es_data is None or es_data.empty:
                logger.error('[ES-ARIMA-GARCH] Failed to fetch ES data')
                return None, None
            
            # Align data
            es_aligned, stock_aligned, alignment_info = self.futures_handler.align_es_stock_data(
                es_data, stock_data
            )
            
            if es_aligned is None or stock_aligned is None:
                logger.error('[ES-ARIMA-GARCH] Data alignment failed')
                return None, None
            
            # Calculate returns
            es_returns, stock_returns, correlation = self.futures_handler.calculate_returns_aligned(
                es_aligned, stock_aligned
            )
            
            if es_returns is None or stock_returns is None:
                logger.error('[ES-ARIMA-GARCH] Returns calculation failed')
                return None, None
            
            # Store data
            self.es_data = es_aligned
            self.stock_data = stock_aligned
            self.correlation_with_es = correlation
            self.last_stock_price = stock_aligned['Close'].iloc[-1]
            
            logger.info(f'[ES-ARIMA-GARCH] Stock-ES correlation: {self.correlation_with_es:.3f}')
            
            return stock_returns, es_returns
            
        except Exception as e:
            logger.error(f'[ES-ARIMA-GARCH] Data fetch failed: {e}')
            import traceback
            logger.error(traceback.format_exc())
            return None, None
    
    def fit(self, stock_returns, es_returns):
        """
        Fit ARIMA-GARCH with ES as exogenous variable
        
        Args:
            stock_returns: Stock return series
            es_returns: ES return series (exogenous)
            
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            logger.info('[ES-ARIMA-GARCH] Fitting model...')
            
            # Align data
            common_idx = stock_returns.index.intersection(es_returns.index)
            stock_ret = stock_returns.loc[common_idx]
            es_ret = es_returns.loc[common_idx]
            
            if len(stock_ret) < 50:
                logger.error('[ES-ARIMA-GARCH] Insufficient data for fitting')
                return False
            
            # Fit ARIMA with ES as exogenous
            logger.info(f'[ES-ARIMA-GARCH] ARIMA{self.arima_order} with ES exogenous...')
            self.arima_model = ARIMA(stock_ret, order=self.arima_order, exog=es_ret)
            self.arima_results = self.arima_model.fit()
            
            logger.info(f'[ES-ARIMA-GARCH] ARIMA AIC: {self.arima_results.aic:.2f}')
            if len(self.arima_results.params) > len(self.arima_order):
                es_coef = self.arima_results.params.iloc[-1]
                logger.info(f'[ES-ARIMA-GARCH] ES coefficient: {es_coef:.4f}')
            
            # Fit GARCH on residuals
            residuals = self.arima_results.resid
            logger.info(f'[ES-ARIMA-GARCH] GARCH{self.garch_order}...')
            self.garch_model = arch_model(residuals, vol='Garch', 
                                         p=self.garch_order[0], q=self.garch_order[1])
            self.garch_results = self.garch_model.fit(disp='off')
            
            logger.info('[ES-ARIMA-GARCH] Model fitted successfully')
            
            return True
            
        except Exception as e:
            logger.error(f'[ES-ARIMA-GARCH] Fit failed: {e}')
            import traceback
            logger.error(traceback.format_exc())
            return False
    
    def forecast_with_es(self, es_forecast_returns, steps=5):
        """
        Forecast stock given ES forecast
        
        Args:
            es_forecast_returns: Forecasted ES returns (array-like)
            steps: Number of steps to forecast
            
        Returns:
            Dict: Forecast results with prices, returns, volatility, confidence intervals
        """
        try:
            if self.arima_results is None:
                logger.error('[ES-ARIMA-GARCH] Model not fitted')
                return None
            
            # Convert to array if needed
            es_exog = np.array(es_forecast_returns).reshape(-1, 1)
            
            if len(es_exog) < steps:
                logger.warning(f'[ES-ARIMA-GARCH] ES forecast has {len(es_exog)} steps, but {steps} requested. Using available data.')
                steps = len(es_exog)
                es_exog = es_exog[:steps]
            
            # Forecast with ES conditioning
            forecast_result = self.arima_results.get_forecast(
                steps=steps, 
                exog=es_exog
            )
            
            predicted_returns = forecast_result.predicted_mean.values
            
            # GARCH volatility forecast
            try:
                garch_forecast = self.garch_results.forecast(horizon=steps, reindex=False)
                if hasattr(garch_forecast, 'variance'):
                    predicted_volatility = np.sqrt(garch_forecast.variance.values[-1, :])
                else:
                    predicted_volatility = np.sqrt(np.maximum(garch_forecast, 0))
            except Exception as e:
                logger.warning(f'[ES-ARIMA-GARCH] GARCH forecast failed: {e}, using residual std')
                predicted_volatility = np.full(steps, np.std(self.arima_results.resid))
            
            # Convert returns back to prices
            prices = [self.last_stock_price]
            for ret in predicted_returns:
                next_price = prices[-1] * np.exp(ret)
                prices.append(next_price)
            
            predicted_prices = prices[1:]
            
            # Calculate confidence intervals
            ci_lower = [p - 1.96 * (p * v) for p, v in zip(predicted_prices, predicted_volatility)]
            ci_upper = [p + 1.96 * (p * v) for p, v in zip(predicted_prices, predicted_volatility)]
            
            result = {
                'forecast_prices': predicted_prices,
                'forecast_returns': predicted_returns.tolist(),
                'forecast_volatility': (predicted_volatility * 100).tolist(),
                'ci_lower_95': ci_lower,
                'ci_upper_95': ci_upper,
                'es_correlation': self.correlation_with_es,
                'model_name': 'ES-Conditional ARIMA-GARCH'
            }
            
            logger.info('[ES-ARIMA-GARCH] Forecast generated')
            return result
            
        except Exception as e:
            logger.error(f'[ES-ARIMA-GARCH] Forecast failed: {e}')
            import traceback
            logger.error(traceback.format_exc())
            return None
    
    def analyze_es_impact(self):
        """
        Analyze how much ES drives the stock
        
        Returns:
            Dict: Analysis results with correlation, slope, R-squared
        """
        try:
            if self.es_data is None or self.stock_data is None:
                logger.error('[ES-ARIMA-GARCH] Data not loaded')
                return None
            
            stock_ret = np.log(self.stock_data['Close'] / self.stock_data['Close'].shift(1)).dropna()
            es_ret = np.log(self.es_data['Close'] / self.es_data['Close'].shift(1)).dropna()
            
            # Align
            common_idx = stock_ret.index.intersection(es_ret.index)
            stock_ret_aligned = stock_ret.loc[common_idx]
            es_ret_aligned = es_ret.loc[common_idx]
            
            slope, intercept, r_value, p_value, std_err = linregress(es_ret_aligned, stock_ret_aligned)
            
            result = {
                'correlation': self.correlation_with_es,
                'regression_slope': slope,  # How much stock moves vs ES
                'r_squared': r_value ** 2,  # % of stock variance explained by ES
                'interpretation': {
                    'slope': f'For every 1% ES moves, {self.stock_symbol} moves {slope:.2f}%',
                    'r_squared': f'{r_value**2*100:.1f}% of {self.stock_symbol} variance from ES'
                }
            }
            
            logger.info(f'[ES-ARIMA-GARCH] ES Impact Analysis: {result}')
            return result
            
        except Exception as e:
            logger.error(f'[ES-ARIMA-GARCH] Analysis failed: {e}')
            import traceback
            logger.error(traceback.format_exc())
            return None

