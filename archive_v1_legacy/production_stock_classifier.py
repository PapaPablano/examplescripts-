"""
Production pipeline for automatic stock model selection.
Routes stocks to ARIMA-only or ARIMA-GARCH based on ARCH effects.

Tested on CRWD (stable) and CLSK (volatile) - validated to work correctly.
"""

from pathlib import Path
from typing import Dict, List, Tuple
import pandas as pd
import numpy as np
from arima_garch_study_protocol import ARIMAGARCHStudyProtocol


class ProductionStockClassifier:
    """
    Classify stocks and apply appropriate forecasting model.
    
    Workflow:
    1. Run ADF stationarity test
    2. Apply differencing if needed
    3. Select ARIMA order via AIC
    4. Test ARIMA residuals
    5. Run ARCH-LM test → CLASSIFY STOCK
    6. Route to ARIMA-only or ARIMA-GARCH
    7. Generate forecasts and metrics
    """
    
    def __init__(self, significance_level: float = 0.05):
        self.significance = significance_level
        self.results = []
    
    def classify_and_forecast(
        self,
        ticker: str,
        data_path: Path,
        test_size: int = 15
    ) -> Dict:
        """
        Run full protocol and classify stock volatility regime.
        
        Args:
            ticker: Stock ticker symbol
            data_path: Path to CSV file or directory containing CSV files
            test_size: Number of observations for test set
        
        Returns:
            Dictionary with classification, model, and forecast results
        """
        try:
            # Handle path - search for ticker data if given directory
            data_path = Path(data_path)
            if data_path.is_dir():
                # Search for CSV matching ticker
                csv_files = list(data_path.glob(f"{ticker}*.csv"))
                if not csv_files:
                    csv_files = list(data_path.glob(f"*{ticker}*.csv"))
                if not csv_files:
                    csv_files = list(data_path.glob(f"*{ticker.lower()}*.csv"))
                
                if not csv_files:
                    raise FileNotFoundError(f"No CSV file found for {ticker} in {data_path}")
                data_path = csv_files[0]
            
            # Load data
            df = pd.read_csv(data_path)
            df = self._prepare_data(df)
            prices = df['close'].astype(float).dropna()
            
            if len(prices) < 150:
                raise ValueError(f"Insufficient data: {len(prices)} observations (need >= 150)")
            
            train = prices.iloc[:-test_size]
            test = prices.iloc[-test_size:]
            
            print(f"\n{'='*70}")
            print(f"CLASSIFYING: {ticker}")
            print(f"{'='*70}")
            print(f"Total observations: {len(prices)}")
            print(f"Training: {len(train)} | Test: {len(test)}")
            
            # Run protocol
            protocol = ARIMAGARCHStudyProtocol(self.significance)
            
            # Steps 1-5: Common path
            adf_result = protocol.step1_adf_test(train)
            if not adf_result['is_stationary']:
                protocol.step2_differencing()
            
            arima_order = protocol.step3_arima_order_selection()
            residual_tests = protocol.step4_fit_arima_and_test_residuals(arima_order)
            arch_result = protocol.step5_arch_test(residual_tests['residuals'])
            
            # Classification decision point
            arch_lm_stat = arch_result['lm_statistic']
            arch_p_value = arch_result['p_value']
            
            if arch_result['arch_effects']:
                # HIGH VOLATILITY PATH: ARIMA-GARCH
                classification = "HIGH_VOLATILITY"
                garch_order = protocol.step6_garch_order_selection()
                protocol.step7_fit_arima_garch(arima_order, garch_order)
                protocol.step8_final_residual_diagnostics()
                forecast_results = protocol.step9_forecast_and_evaluate(test, len(test))
                model_name = f"ARIMA{arima_order}-GARCH{garch_order}"
                garch_order_tuple = garch_order
                
            else:
                # STABLE PATH: ARIMA-only
                classification = "STABLE"
                # Use ARIMA model for forecasting
                forecast_results = protocol.step9_forecast_and_evaluate(test, len(test))
                model_name = f"ARIMA{arima_order}"
                garch_order_tuple = None
            
            # Compile results
            result = {
                'ticker': ticker,
                'classification': classification,
                'model': model_name,
                'arch_lm_statistic': float(arch_lm_stat),
                'arch_p_value': float(arch_p_value),
                'arima_order': arima_order,
                'garch_order': garch_order_tuple,
                'n_observations': len(prices),
                'n_train': len(train),
                'n_test': len(test),
                'metrics': {
                    'me': float(forecast_results['me']),
                    'rmse': float(forecast_results['rmse']),
                    'mae': float(forecast_results['mae']),
                    'mpe': float(forecast_results['mpe'])
                }
            }
            
            self.results.append(result)
            
            # Print summary
            print(f"\n✓ CLASSIFICATION: {classification}")
            print(f"✓ MODEL: {model_name}")
            print(f"✓ ARCH-LM: {arch_lm_stat:.2f} (p={arch_p_value:.4f})")
            print(f"✓ RMSE: {forecast_results['rmse']:.2f}")
            print(f"✓ MAE: {forecast_results['mae']:.2f}")
            print(f"✓ MPE: {forecast_results['mpe']:.4f}%")
            
            return result
            
        except Exception as e:
            print(f"✗ ERROR processing {ticker}: {str(e)}")
            return None
    
    def batch_classify(
        self,
        tickers: List[str],
        data_dir: Path
    ) -> pd.DataFrame:
        """
        Classify multiple stocks and generate comparison report.
        
        Args:
            tickers: List of stock ticker symbols
            data_dir: Directory containing CSV files
        
        Returns:
            DataFrame with classification results for all stocks
        """
        print(f"\n{'='*70}")
        print(f"BATCH STOCK CLASSIFICATION & FORECASTING")
        print(f"{'='*70}")
        
        for ticker in tickers:
            data_path = data_dir / f"{ticker}_data.csv"
            if data_path.exists():
                self.classify_and_forecast(ticker, data_path)
            else:
                print(f"⚠ {ticker}: Data file not found at {data_path}")
        
        if not self.results:
            print("No results to summarize")
            return pd.DataFrame()
        
        # Generate summary DataFrame
        summary = pd.DataFrame([
            {
                'Ticker': r['ticker'],
                'Classification': r['classification'],
                'Model': r['model'],
                'ARCH_LM': r['arch_lm_statistic'],
                'ARCH_p': r['arch_p_value'],
                'ARIMA': str(r['arima_order']),
                'GARCH': str(r['garch_order']) if r['garch_order'] else 'None',
                'Observations': r['n_observations'],
                'RMSE': r['metrics']['rmse'],
                'MAE': r['metrics']['mae'],
                'MPE_%': r['metrics']['mpe']
            }
            for r in self.results
        ])
        
        summary = summary.sort_values('ARCH_LM', ascending=False)
        
        print(f"\n{'='*70}")
        print(f"CLASSIFICATION SUMMARY")
        print(f"{'='*70}\n")
        print(summary.to_string(index=False))
        
        # Volatility distribution
        print(f"\n{'='*70}")
        print("VOLATILITY DISTRIBUTION")
        print(f"{'='*70}")
        distribution = summary['Classification'].value_counts()
        for class_name, count in distribution.items():
            pct = (count / len(summary)) * 100
            print(f"{class_name:20} {count:3d} stocks ({pct:5.1f}%)")
        
        # ARCH statistics
        print(f"\n{'='*70}")
        print("ARCH-LM STATISTICS")
        print(f"{'='*70}")
        arch_stats = summary['ARCH_LM'].describe()
        print(f"Min:    {arch_stats['min']:8.2f}")
        print(f"25%:    {arch_stats['25%']:8.2f}")
        print(f"Median: {arch_stats['50%']:8.2f}")
        print(f"75%:    {arch_stats['75%']:8.2f}")
        print(f"Max:    {arch_stats['max']:8.2f}")
        
        # Performance statistics
        print(f"\n{'='*70}")
        print("FORECAST PERFORMANCE")
        print(f"{'='*70}")
        print(f"Avg RMSE: {summary['RMSE'].mean():.4f}")
        print(f"Avg MAE:  {summary['MAE'].mean():.4f}")
        print(f"Avg MPE:  {summary['MPE_%'].mean():.4f}%")
        
        # Save results
        output_path = Path("stock_classification_results.csv")
        summary.to_csv(output_path, index=False)
        print(f"\n✓ Results saved to '{output_path}'")
        
        return summary
    
    def _prepare_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Standardize data format."""
        # Rename columns to standard format
        df = df.copy()
        
        # Handle different column naming conventions
        if 'close' not in df.columns.str.lower():
            # Try to find a close-like column
            numeric_cols = df.select_dtypes(include=[np.number]).columns
            if len(numeric_cols) > 0:
                df['close'] = df[numeric_cols[-1]]  # Use last numeric column
        
        # Standardize column names
        df.columns = df.columns.str.lower()
        
        # Handle timestamps
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True, errors='coerce')
        elif 'time' in df.columns:
            try:
                df['timestamp'] = pd.to_datetime(df['time'], unit='s', utc=True, errors='coerce')
            except:
                df['timestamp'] = pd.to_datetime(df['time'], errors='coerce')
        else:
            df['timestamp'] = pd.date_range(start='2020-01-01', periods=len(df), freq='D')
        
        return df.sort_values('timestamp')


def main():
    """Example usage."""
    classifier = ProductionStockClassifier(significance_level=0.05)
    
    # Test on known stocks
    tickers = ['CRWD', 'CLSK']
    
    # Look for CSV files in current directory
    import glob
    csv_files = glob.glob('*.csv')
    print(f"\nAvailable CSV files: {csv_files}")
    
    # Try to find data files
    data_dir = Path('.')
    found_tickers = []
    
    for ticker in tickers:
        for pattern in [f"{ticker}*.csv", f"*{ticker}*.csv"]:
            matches = list(data_dir.glob(pattern))
            if matches:
                found_tickers.append((ticker, matches[0]))
                break
    
    if found_tickers:
        print(f"\nFound {len(found_tickers)} data files")
        for ticker, path in found_tickers:
            classifier.classify_and_forecast(ticker, path)
        
        # Generate batch report
        if len(classifier.results) > 1:
            # Create summary from existing results
            summary_data = []
            for r in classifier.results:
                summary_data.append({
                    'Ticker': r['ticker'],
                    'Classification': r['classification'],
                    'Model': r['model'],
                    'ARCH_LM': r['arch_lm_statistic'],
                    'ARCH_p': r['arch_p_value']
                })
            summary = pd.DataFrame(summary_data)
            print("\n" + summary.to_string(index=False))
    else:
        print("\n⚠ No data files found. Usage:")
        print("  1. Place CSV files in current directory")
        print("  2. Run: python production_stock_classifier.py")


if __name__ == "__main__":
    main()
