#!/usr/bin/env python3
"""
ARIMA-GARCH Standalone Forecasting Script

High-quality wrapper around the production ARIMA-GARCH forecaster.
Provides command-line interface for statistical time series forecasting
with volatility modeling.

Usage:
    python arima_garch_forecast.py data.csv --symbol TSM --forecast-days 5 --plot

Author: ML Analysis Platform Team
Date: October 28, 2025
"""

import sys
import argparse
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta
import logging
import warnings
warnings.filterwarnings('ignore')

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.option_analysis.forecasting import ARIMAGARCHForecaster, compute_log_returns
from statsmodels.tsa.stattools import adfuller

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class StandaloneARIMAGARCHForecaster:
    """
    Standalone ARIMA-GARCH forecaster with CLI interface.
    Wraps production forecaster with user-friendly features.
    """
    
    def __init__(self, arima_order=(1, 1, 1), garch_order=(1, 1), 
                 distribution='studentst', volatility='GARCH'):
        """
        Initialize forecaster.
        
        Args:
            arima_order: (p, d, q) for ARIMA model
            garch_order: (p, q) for GARCH model
            distribution: Error distribution ('normal' or 'studentst')
            volatility: Volatility model type ('GARCH', 'EGARCH', etc.)
        """
        self.forecaster = ARIMAGARCHForecaster(
            arima_order=arima_order,
            garch_order=garch_order,
            distribution=distribution,
            volatility=volatility
        )
        self.fitted_result = None
        self.original_prices = None
        self.symbol = None
        
    def load_data(self, file_path, price_column='close', date_column='timestamp'):
        """
        Load price data from CSV file.
        
        Args:
            file_path: Path to CSV file
            price_column: Column name for prices
            date_column: Column name for dates
            
        Returns:
            pandas.Series: Price series with datetime index
        """
        logger.info(f"Loading data from {file_path}")
        
        df = pd.read_csv(file_path)
        
        # Handle different column name formats
        columns_lower = {col.lower(): col for col in df.columns}
        
        if date_column.lower() in columns_lower:
            date_col = columns_lower[date_column.lower()]
        elif 'date' in columns_lower:
            date_col = columns_lower['date']
        elif 'time' in columns_lower:
            date_col = columns_lower['time']
        else:
            date_col = df.columns[0]
            logger.warning(f"Date column not found, using first column: {date_col}")
        
        if price_column.lower() in columns_lower:
            price_col = columns_lower[price_column.lower()]
        elif 'price' in columns_lower:
            price_col = columns_lower['price']
        else:
            price_col = df.columns[1]
            logger.warning(f"Price column not found, using second column: {price_col}")
        
        # Convert to datetime
        df[date_col] = pd.to_datetime(df[date_col])
        df = df.set_index(date_col)
        df = df.sort_index()
        
        # Extract price series
        prices = df[price_col].dropna()
        
        logger.info(f"Loaded {len(prices)} price points")
        logger.info(f"Date range: {prices.index[0]} to {prices.index[-1]}")
        logger.info(f"Price range: ${prices.min():.2f} to ${prices.max():.2f}")
        
        return prices
    
    def check_stationarity(self, series):
        """
        Check if series is stationary using Augmented Dickey-Fuller test.
        
        Args:
            series: Time series to test
            
        Returns:
            dict: Test results
        """
        logger.info("Checking stationarity with ADF test...")
        
        result = adfuller(series, autolag='AIC')
        
        test_result = {
            'test_statistic': result[0],
            'p_value': result[1],
            'critical_values': result[4],
            'is_stationary': result[1] < 0.05
        }
        
        logger.info(f"ADF Statistic: {test_result['test_statistic']:.4f}")
        logger.info(f"p-value: {test_result['p_value']:.4f}")
        logger.info(f"Stationary: {test_result['is_stationary']}")
        
        return test_result
    
    def fit(self, prices, symbol='UNKNOWN'):
        """
        Fit ARIMA-GARCH model to price data.
        
        Args:
            prices: Price series
            symbol: Stock symbol
        """
        self.original_prices = prices
        self.symbol = symbol
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Fitting ARIMA-GARCH model for {symbol}")
        logger.info(f"{'='*60}")
        
        # Check stationarity of returns (not prices)
        returns = compute_log_returns(prices)
        self.check_stationarity(returns)
        
        # Fit model using production forecaster
        logger.info("\nFitting ARIMA-GARCH model...")
        self.fitted_result = self.forecaster.fit(prices)
        
        logger.info("✓ Model fitted successfully")
        logger.info(f"  ARIMA order: {self.forecaster.arima_order}")
        logger.info(f"  GARCH order: {self.forecaster.garch_order}")
        
        # Display model diagnostics
        if hasattr(self.fitted_result, 'information_criteria'):
            logger.info("\nModel Information Criteria:")
            for criterion, value in self.fitted_result.information_criteria.items():
                logger.info(f"  {criterion}: {value:.2f}")
        
    def forecast(self, forecast_days=5):
        """
        Generate forecast for specified number of days.
        
        Args:
            forecast_days: Number of days to forecast
            
        Returns:
            pandas.DataFrame: Forecast results
        """
        if self.fitted_result is None:
            raise ValueError("Model must be fitted before forecasting")
        
        logger.info(f"\nGenerating {forecast_days}-day forecast...")
        
        # Get forecast from fitted model
        forecast_dict = self.fitted_result.forecast(horizon=forecast_days)
        
        # Get last price and date
        last_price = self.original_prices.iloc[-1]
        last_date = self.original_prices.index[-1]
        
        # Create future dates
        if isinstance(last_date, pd.Timestamp):
            freq = pd.infer_freq(self.original_prices.index) or 'D'
            future_dates = pd.date_range(start=last_date, periods=forecast_days+1, freq=freq)[1:]
        else:
            future_dates = range(1, forecast_days+1)
        
        # Convert log returns to price forecasts
        mean_returns = forecast_dict['mean']
        volatility = forecast_dict['volatility']
        
        # Cumulative sum of returns to get price path
        forecasted_prices = last_price * np.exp(np.cumsum(mean_returns))
        
        # Calculate confidence intervals (95%)
        z_score = 1.96  # 95% confidence
        cumulative_vol = np.sqrt(np.cumsum(volatility**2))
        
        upper_bound = last_price * np.exp(np.cumsum(mean_returns) + z_score * cumulative_vol)
        lower_bound = last_price * np.exp(np.cumsum(mean_returns) - z_score * cumulative_vol)
        
        # Create results dataframe
        results = pd.DataFrame({
            'date': future_dates,
            'forecasted_price': forecasted_prices,
            'lower_95': lower_bound,
            'upper_95': upper_bound,
            'expected_return_%': mean_returns * 100,
            'volatility_%': volatility * 100
        })
        
        results['symbol'] = self.symbol
        results['forecast_generated'] = datetime.now().isoformat()
        
        # Calculate directional signal
        price_change_pct = ((forecasted_prices[-1] - last_price) / last_price) * 100
        
        if price_change_pct > 2:
            signal = 'BUY'
            signal_strength = min(price_change_pct / 5, 1.0)  # Normalize to 0-1
        elif price_change_pct < -2:
            signal = 'SELL'
            signal_strength = min(abs(price_change_pct) / 5, 1.0)
        else:
            signal = 'HOLD'
            signal_strength = 0.5
        
        results['signal'] = signal
        results['signal_strength'] = signal_strength
        
        logger.info(f"\nForecast Summary:")
        logger.info(f"  Current Price: ${last_price:.2f}")
        logger.info(f"  {forecast_days}-Day Forecast: ${forecasted_prices[-1]:.2f}")
        logger.info(f"  Expected Change: {price_change_pct:+.2f}%")
        logger.info(f"  Trading Signal: {signal} (strength: {signal_strength:.2f})")
        logger.info(f"  95% Confidence Range: ${lower_bound[-1]:.2f} - ${upper_bound[-1]:.2f}")
        
        return results
    
    def save_forecast(self, forecast_df, output_path=None):
        """
        Save forecast to CSV file.
        
        Args:
            forecast_df: Forecast dataframe
            output_path: Output file path (auto-generated if None)
        """
        if output_path is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_path = f"{self.symbol}_arima_garch_forecast_{timestamp}.csv"
        
        forecast_df.to_csv(output_path, index=False)
        logger.info(f"\n✓ Forecast saved to: {output_path}")
        
        return output_path
    
    def plot_forecast(self, forecast_df, save_plot=True):
        """
        Create visualization of forecast.
        
        Args:
            forecast_df: Forecast dataframe
            save_plot: Whether to save plot to file
        """
        try:
            import matplotlib.pyplot as plt
            import matplotlib.dates as mdates
            
            plt.style.use('seaborn-v0_8-darkgrid')
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10))
            
            # Plot 1: Price forecast with confidence intervals
            historical_dates = self.original_prices.index[-30:]  # Last 30 points
            historical_prices = self.original_prices.iloc[-30:]
            
            ax1.plot(historical_dates, historical_prices, 'b-', linewidth=2, label='Historical Prices')
            ax1.plot(forecast_df['date'], forecast_df['forecasted_price'], 'r--', linewidth=2, label='Forecast')
            ax1.fill_between(forecast_df['date'], 
                            forecast_df['lower_95'], 
                            forecast_df['upper_95'],
                            alpha=0.3, color='red', label='95% Confidence Interval')
            
            ax1.set_xlabel('Date', fontsize=12)
            ax1.set_ylabel('Price ($)', fontsize=12)
            ax1.set_title(f'{self.symbol} - ARIMA-GARCH Price Forecast', fontsize=14, fontweight='bold')
            ax1.legend(loc='best', fontsize=10)
            ax1.grid(True, alpha=0.3)
            
            # Format x-axis dates
            if isinstance(forecast_df['date'].iloc[0], pd.Timestamp):
                ax1.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
                ax1.xaxis.set_major_locator(mdates.AutoDateLocator())
                plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45, ha='right')
            
            # Plot 2: Expected returns and volatility
            ax2_vol = ax2.twinx()
            
            bars = ax2.bar(range(len(forecast_df)), forecast_df['expected_return_%'], 
                          alpha=0.6, label='Expected Return (%)', color='steelblue')
            line = ax2_vol.plot(range(len(forecast_df)), forecast_df['volatility_%'], 
                               'r-', linewidth=2, marker='o', label='Volatility (%)', markersize=6)
            
            ax2.set_xlabel('Forecast Day', fontsize=12)
            ax2.set_ylabel('Expected Return (%)', fontsize=12, color='steelblue')
            ax2_vol.set_ylabel('Volatility (%)', fontsize=12, color='red')
            ax2.set_title('Expected Returns and Volatility Forecast', fontsize=14, fontweight='bold')
            ax2.axhline(y=0, color='black', linestyle='-', linewidth=0.8, alpha=0.5)
            ax2.set_xticks(range(len(forecast_df)))
            ax2.set_xticklabels([f'Day {i+1}' for i in range(len(forecast_df))])
            
            # Combined legend
            lines1, labels1 = ax2.get_legend_handles_labels()
            lines2, labels2 = ax2_vol.get_legend_handles_labels()
            ax2.legend(lines1 + lines2, labels1 + labels2, loc='best', fontsize=10)
            
            plt.tight_layout()
            
            if save_plot:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                plot_path = f"{self.symbol}_arima_garch_forecast_{timestamp}.png"
                plt.savefig(plot_path, dpi=300, bbox_inches='tight')
                logger.info(f"✓ Plot saved to: {plot_path}")
            
            plt.show()
            
        except ImportError:
            logger.warning("Matplotlib not available. Skipping plot generation.")
        except Exception as e:
            logger.error(f"Error generating plot: {e}")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description='ARIMA-GARCH Statistical Forecasting',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic forecast
  python arima_garch_forecast.py data/raw/TSM_prices.csv --symbol TSM

  # 10-day forecast with visualization
  python arima_garch_forecast.py data.csv --symbol CRWD --forecast-days 10 --plot

  # Custom ARIMA-GARCH orders
  python arima_garch_forecast.py data.csv --symbol AAPL --arima-order 2,1,2 --garch-order 1,1

  # Specify columns
  python arima_garch_forecast.py data.csv --symbol TSM --price-col Close --date-col Date
        """
    )
    
    parser.add_argument('data_file', help='Path to CSV file containing price data')
    parser.add_argument('--symbol', required=True, help='Stock symbol')
    parser.add_argument('--forecast-days', type=int, default=5, help='Number of days to forecast (default: 5)')
    parser.add_argument('--arima-order', default='1,1,1', help='ARIMA order as p,d,q (default: 1,1,1)')
    parser.add_argument('--garch-order', default='1,1', help='GARCH order as p,q (default: 1,1)')
    parser.add_argument('--distribution', default='studentst', choices=['normal', 'studentst'],
                       help='Error distribution (default: studentst)')
    parser.add_argument('--volatility', default='GARCH', choices=['GARCH', 'EGARCH', 'FIGARCH'],
                       help='Volatility model type (default: GARCH)')
    parser.add_argument('--price-col', default='close', help='Price column name (default: close)')
    parser.add_argument('--date-col', default='timestamp', help='Date column name (default: timestamp)')
    parser.add_argument('--output', help='Output CSV file path (auto-generated if not specified)')
    parser.add_argument('--plot', action='store_true', help='Generate forecast visualization')
    parser.add_argument('--no-save', action='store_true', help='Do not save forecast to CSV')
    
    args = parser.parse_args()
    
    # Parse ARIMA and GARCH orders
    arima_order = tuple(map(int, args.arima_order.split(',')))
    garch_order = tuple(map(int, args.garch_order.split(',')))
    
    if len(arima_order) != 3:
        parser.error("ARIMA order must be three values: p,d,q")
    if len(garch_order) != 2:
        parser.error("GARCH order must be two values: p,q")
    
    try:
        # Initialize forecaster
        forecaster = StandaloneARIMAGARCHForecaster(
            arima_order=arima_order,
            garch_order=garch_order,
            distribution=args.distribution,
            volatility=args.volatility
        )
        
        # Load data
        prices = forecaster.load_data(args.data_file, args.price_col, args.date_col)
        
        # Fit model
        forecaster.fit(prices, args.symbol)
        
        # Generate forecast
        forecast_df = forecaster.forecast(args.forecast_days)
        
        # Save forecast
        if not args.no_save:
            forecaster.save_forecast(forecast_df, args.output)
        
        # Generate plot
        if args.plot:
            forecaster.plot_forecast(forecast_df, save_plot=True)
        
        logger.info(f"\n{'='*60}")
        logger.info("ARIMA-GARCH Forecasting Complete")
        logger.info(f"{'='*60}\n")
        
        return 0
        
    except Exception as e:
        logger.error(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())
