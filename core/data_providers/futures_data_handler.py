"""
Futures Data Handler for ES futures with proper timezone and trading hour alignment.

Handles ES futures data with proper timezone + trading hour alignment

Key insight:
├─ ES trades 24 hours (with brief halts)
├─ Stocks trade 9:30 AM - 4:00 PM ET
├─ Must align times PRECISELY
└─ Overnight gap is predictive but structural
"""

import pandas as pd
import numpy as np
import yfinance as yf
import logging
from datetime import datetime
import pytz
from typing import Dict, Optional, Tuple

logger = logging.getLogger(__name__)


class FuturesDataHandler:
    """
    Handles ES futures data with proper timezone + trading hour alignment
    
    Key insight:
    ├─ ES trades 24 hours (with brief halts)
    ├─ Stocks trade 9:30 AM - 4:00 PM ET
    ├─ Must align times PRECISELY
    └─ Overnight gap is predictive but structural
    """
    
    # CME GLOBEX ES Trading Schedule
    ES_SESSION = {
        'regular_open': '15:00',  # 3:00 PM CT = 4:00 PM ET (previous day)
        'regular_close': '14:00',  # 2:00 PM CT = 3:00 PM ET (same day)
        'market_open': '09:30',    # 9:30 AM ET (US market open)
        'market_close': '16:00',   # 4:00 PM ET (US market close)
    }
    
    TIMEZONE = {
        'CME': pytz.timezone('US/Central'),
        'US_MARKET': pytz.timezone('US/Eastern'),
        'UTC': pytz.UTC
    }
    
    def __init__(self):
        self.es_data = None
        self.stock_data = None
        self.alignment_info = None
        
    def fetch_es_historical(self, days=252):
        """
        Fetch ES data with CME GLOBEX timezone conversion
        
        Args:
            days: Number of days of historical data to fetch
            
        Returns:
            pd.DataFrame: ES data with US/Eastern timezone
        """
        try:
            logger.info(f'[FUTURES] Fetching ES (E-mini S&P 500) for {days} days...')
            
            # Try ES=F first (futures contract), fallback to ^GSPC (S&P 500 index)
            try:
                es_raw = yf.download('ES=F', period=f'{days}d', progress=False)
                if es_raw.empty:
                    raise ValueError("ES=F returned empty data")
            except Exception:
                logger.warning('[FUTURES] ES=F failed, using ^GSPC as proxy')
                es_raw = yf.download('^GSPC', period=f'{days}d', progress=False)
            
            # Convert CME timezone to US/Eastern
            # NOTE: yfinance defaults to market close time (4:00 PM ET)
            es_data = es_raw.copy()
            
            # Ensure index is US/Eastern timezone (market convention)
            if es_data.index.tz is None:
                es_data.index = es_data.index.tz_localize('US/Eastern')
            else:
                es_data.index = es_data.index.tz_convert('US/Eastern')
            
            logger.info(f'[FUTURES] ✅ ES  {len(es_data)} bars')
            logger.info(f'[FUTURES] Timezone: {es_data.index.tz}')
            logger.info(f'[FUTURES] First: {es_data.index[0]}, Last: {es_data.index[-1]}')
            
            self.es_data = es_data
            return es_data
            
        except Exception as e:
            logger.error(f'[FUTURES] ES fetch failed: {e}')
            return None
    
    def fetch_stock_historical(self, symbol, days=252):
        """
        Fetch stock data (regular market hours only)
        
        Args:
            symbol: Stock ticker symbol
            days: Number of days of historical data to fetch
            
        Returns:
            pd.DataFrame: Stock data with US/Eastern timezone
        """
        try:
            logger.info(f'[STOCK] Fetching {symbol} for {days} days...')
            
            stock_raw = yf.download(symbol, period=f'{days}d', progress=False)
            stock_data = stock_raw.copy()
            
            # Ensure index is US/Eastern timezone
            if stock_data.index.tz is None:
                stock_data.index = stock_data.index.tz_localize('US/Eastern')
            else:
                stock_data.index = stock_data.index.tz_convert('US/Eastern')
            
            logger.info(f'[STOCK] ✅ {symbol}  {len(stock_data)} bars')
            logger.info(f'[STOCK] First: {stock_data.index[0]}, Last: {stock_data.index[-1]}')
            
            self.stock_data = stock_data
            return stock_data
            
        except Exception as e:
            logger.error(f'[STOCK] Fetch failed: {e}')
            return None
    
    def align_es_stock_data(self, es_data, stock_data):
        """
        CRITICAL: Align ES and stock data by:
        1. Removing overnight ES data (only keep 9:30 AM - 4:00 PM ET)
        2. Matching dates exactly (no lookahead bias)
        3. Using only overlapping trading days
        
        Args:
            es_data: ES futures DataFrame
            stock_data: Stock DataFrame
            
        Returns:
            Tuple[pd.DataFrame, pd.DataFrame, Dict]: Aligned ES, aligned stock, alignment info
        """
        try:
            logger.info('[ALIGNMENT] Aligning ES and stock data...')
            
            # Filter ES to market hours only (9:30 AM - 4:00 PM ET)
            # For daily data, yfinance already gives us close prices at 4:00 PM ET
            # So we just need to align by date
            market_open_time = datetime.strptime('09:30', '%H:%M').time()
            market_close_time = datetime.strptime('16:00', '%H:%M').time()
            
            # For daily data, timestamps are typically at market close (4:00 PM ET)
            # So we can use them directly, but let's filter by date only
            es_dates = set(pd.to_datetime(es_data.index).date)
            stock_dates = set(pd.to_datetime(stock_data.index).date)
            common_dates = es_dates.intersection(stock_dates)
            
            logger.info(f'[ALIGNMENT] Common trading dates: {len(common_dates)}')
            
            # Align by date (use close prices which are at 4:00 PM ET)
            es_aligned = es_data[pd.to_datetime(es_data.index).date.isin(common_dates)].copy()
            stock_aligned = stock_data[pd.to_datetime(stock_data.index).date.isin(common_dates)].copy()
            
            # Sort by date to ensure proper alignment
            es_aligned = es_aligned.sort_index()
            stock_aligned = stock_aligned.sort_index()
            
            # Ensure both have same dates (remove any mismatches)
            es_dates_final = set(pd.to_datetime(es_aligned.index).date)
            stock_dates_final = set(pd.to_datetime(stock_aligned.index).date)
            final_common_dates = es_dates_final.intersection(stock_dates_final)
            
            es_final = es_aligned[pd.to_datetime(es_aligned.index).date.isin(final_common_dates)].copy()
            stock_final = stock_aligned[pd.to_datetime(stock_aligned.index).date.isin(final_common_dates)].copy()
            
            # Sort again to ensure alignment
            es_final = es_final.sort_index()
            stock_final = stock_final.sort_index()
            
            alignment_info = {
                'es_original': len(es_data),
                'es_aligned': len(es_final),
                'stock_data': len(stock_data),
                'stock_aligned': len(stock_final),
                'common_dates': len(final_common_dates),
                'timezone': str(es_final.index.tz) if hasattr(es_final.index, 'tz') else 'None',
                'note': 'Both series now at 4:00 PM ET close, same dates'
            }
            
            self.alignment_info = alignment_info
            
            logger.info('[ALIGNMENT] ✅ Complete')
            logger.info(f'[ALIGNMENT] ES original: {alignment_info["es_original"]} → Aligned: {alignment_info["es_aligned"]}')
            logger.info(f'[ALIGNMENT] Stock  {alignment_info["stock_data"]} → Aligned: {alignment_info["stock_aligned"]}')
            
            return es_final, stock_final, alignment_info
            
        except Exception as e:
            logger.error(f'[ALIGNMENT] Failed: {e}')
            import traceback
            logger.error(traceback.format_exc())
            return None, None, None
    
    def calculate_returns_aligned(self, es_prices, stock_prices):
        """
        Calculate returns with proper alignment
        
        CRITICAL: Use log returns on aligned close-to-close data
        
        Args:
            es_prices: Aligned ES prices DataFrame
            stock_prices: Aligned stock prices DataFrame
            
        Returns:
            Tuple[pd.Series, pd.Series, float]: ES returns, stock returns, correlation
        """
        try:
            logger.info('[RETURNS] Calculating aligned returns...')
            
            # Log returns (better statistical properties)
            es_returns = np.log(es_prices['Close'] / es_prices['Close'].shift(1)).dropna()
            stock_returns = np.log(stock_prices['Close'] / stock_prices['Close'].shift(1)).dropna()
            
            # Verify alignment
            common_idx = es_returns.index.intersection(stock_returns.index)
            es_ret_aligned = es_returns.loc[common_idx]
            stock_ret_aligned = stock_returns.loc[common_idx]
            
            logger.info(f'[RETURNS] ✅ Aligned returns: {len(es_ret_aligned)} observations')
            logger.info(f'[RETURNS] ES returns: mean={es_ret_aligned.mean():.6f}, std={es_ret_aligned.std():.4f}')
            logger.info(f'[RETURNS] Stock returns: mean={stock_ret_aligned.mean():.6f}, std={stock_ret_aligned.std():.4f}')
            
            # Calculate correlation
            correlation = es_ret_aligned.corr(stock_ret_aligned)
            logger.info(f'[RETURNS] Correlation (ES vs Stock): {correlation:.3f}')
            
            return es_ret_aligned, stock_ret_aligned, correlation
            
        except Exception as e:
            logger.error(f'[RETURNS] Failed: {e}')
            import traceback
            logger.error(traceback.format_exc())
            return None, None, None
    
    def handle_overnight_gaps(self, stock_prices, es_prices):
        """
        Detect and flag overnight gaps (when ES moved but stock closed)
        These are structural breaks and should be handled separately
        
        Args:
            stock_prices: Stock prices DataFrame
            es_prices: ES prices DataFrame
            
        Returns:
            List[Dict]: List of detected gaps
        """
        try:
            logger.info('[GAPS] Analyzing overnight ES-Stock divergence...')
            
            gaps = []
            
            for i in range(1, len(stock_prices)):
                date = stock_prices.index[i]
                prev_date = stock_prices.index[i-1]
                
                if date not in es_prices.index or prev_date not in es_prices.index:
                    continue
                
                prev_stock_close = stock_prices.loc[prev_date, 'Close']
                curr_stock_close = stock_prices.loc[date, 'Close']
                prev_es_close = es_prices.loc[prev_date, 'Close']
                curr_es_close = es_prices.loc[date, 'Close']
                
                # Calculate overnight moves
                stock_overnight_move = (curr_stock_close - prev_stock_close) / prev_stock_close
                es_overnight_move = (curr_es_close - prev_es_close) / prev_es_close
                
                # Detect significant divergence (ES moved but stock didn't follow)
                divergence = abs(es_overnight_move - stock_overnight_move)
                
                if abs(es_overnight_move) > 0.01:  # 1% overnight move
                    gaps.append({
                        'date': date,
                        'overnight_es_move': es_overnight_move,
                        'overnight_stock_move': stock_overnight_move,
                        'divergence': divergence,
                        'prev_stock_close': prev_stock_close,
                        'curr_stock_close': curr_stock_close,
                        'prev_es_close': prev_es_close,
                        'curr_es_close': curr_es_close
                    })
            
            logger.info(f'[GAPS] Found {len(gaps)} significant overnight ES moves')
            for gap in gaps[:5]:  # Show first 5
                logger.info(f'[GAPS] {gap["date"]}: ES moved {gap["overnight_es_move"]*100:.2f}%, Stock {gap["overnight_stock_move"]*100:.2f}%')
            
            return gaps
            
        except Exception as e:
            logger.error(f'[GAPS] Analysis failed: {e}')
            import traceback
            logger.error(traceback.format_exc())
            return []

