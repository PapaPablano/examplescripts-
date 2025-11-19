"""
Automated monitoring of ARIMA-GARCH protocol performance.
Tracks classification accuracy, forecast errors, and model drift.

Generates daily reports on:
- Stock classification distribution
- ARCH-LM statistics across portfolio
- Forecast performance metrics
- Models requiring retraining
"""

from pathlib import Path
from datetime import datetime
import pandas as pd
from production_stock_classifier import ProductionStockClassifier


class AutomatedModelMonitoring:
    """
    Continuous monitoring system for ARIMA-GARCH protocol.
    """
    
    def __init__(self, report_dir: Path = Path("monitoring_reports")):
        self.report_dir = report_dir
        self.report_dir.mkdir(exist_ok=True)
        self.current_results = []
        self.historical_results = []
    
    def run_daily_classification(
        self,
        tickers: list,
        data_dir: Path
    ) -> pd.DataFrame:
        """
        Run daily classification on portfolio of stocks.
        
        Args:
            tickers: List of stock tickers to classify
            data_dir: Directory containing CSV data files
        
        Returns:
            DataFrame with daily results
        """
        classifier = ProductionStockClassifier()
        
        for ticker in tickers:
            # Try multiple file patterns
            for pattern in [f"{ticker}_data.csv", f"{ticker}.csv", f"*{ticker}*.csv"]:
                import glob
                matches = list(data_dir.glob(pattern)) if '*' in pattern else [data_dir / pattern]
                
                for data_path in matches:
                    if data_path.exists():
                        result = classifier.classify_and_forecast(ticker, data_path)
                        if result:
                            self.current_results.append(result)
                        break
        
        return pd.DataFrame(self.current_results)
    
    def generate_daily_report(
        self,
        results_df: pd.DataFrame,
        date: str = None
    ) -> str:
        """
        Generate comprehensive daily monitoring report.
        
        Args:
            results_df: DataFrame with classification results
            date: Report date (default: today)
        
        Returns:
            Formatted report string
        """
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")
        
        if results_df.empty:
            return f"No results for {date}"
        
        # Standardize column names (case-insensitive)
        results_df.columns = results_df.columns.str.lower()
        
        # Classification distribution
        classification_dist = results_df['classification'].value_counts()
        stable_count = classification_dist.get('stable', 0)
        volatile_count = classification_dist.get('high_volatility', 0)
        total_count = len(results_df)
        
        # ARCH-LM statistics
        arch_stats = results_df['arch_lm_statistic'].describe()
        
        # Forecast performance
        rmse_stats = results_df['metrics'].apply(lambda x: x['rmse']).describe()
        mae_stats = results_df['metrics'].apply(lambda x: x['mae']).describe()
        mpe_stats = results_df['metrics'].apply(lambda x: x['mpe']).describe()
        
        # Identify models needing retraining (RMSE > 20th percentile + 1 std)
        rmse_values = results_df['metrics'].apply(lambda x: x['rmse'])
        rmse_threshold = rmse_values.quantile(0.75) + rmse_values.std()
        drift_models = results_df[rmse_values > rmse_threshold]
        
        report = f"""
╔════════════════════════════════════════════════════════════════════╗
║       ARIMA-GARCH PROTOCOL DAILY MONITORING REPORT                 ║
║       Date: {date:40} ║
╚════════════════════════════════════════════════════════════════════╝

CLASSIFICATION DISTRIBUTION
───────────────────────────────────────────────────────────────────
Stable (ARIMA-only):           {stable_count:3d} stocks ({stable_count/total_count*100:5.1f}%)
High Volatility (GARCH):       {volatile_count:3d} stocks ({volatile_count/total_count*100:5.1f}%)
───────────────────────────────────────────────────────────────────
TOTAL:                         {total_count:3d} stocks

ARCH-LM STATISTICS
───────────────────────────────────────────────────────────────────
Min:                          {arch_stats['min']:8.2f}
25th Percentile:              {arch_stats['25%']:8.2f}
Median:                       {arch_stats['50%']:8.2f}
75th Percentile:              {arch_stats['75%']:8.2f}
Max:                          {arch_stats['max']:8.2f}
───────────────────────────────────────────────────────────────────

FORECAST PERFORMANCE
───────────────────────────────────────────────────────────────────
RMSE (Root Mean Squared Error)
  Average:                    {rmse_stats['mean']:8.4f}
  Median:                     {rmse_stats['50%']:8.4f}
  Std Dev:                    {rmse_stats['std']:8.4f}

MAE (Mean Absolute Error)
  Average:                    {mae_stats['mean']:8.4f}
  Median:                     {mae_stats['50%']:8.4f}

MPE (Mean Percentage Error)
  Average:                    {mpe_stats['mean']:8.4f}%
  Median:                     {mpe_stats['50%']:8.4f}%
───────────────────────────────────────────────────────────────────

MODEL DRIFT ALERTS
───────────────────────────────────────────────────────────────────
"""
        
        if len(drift_models) > 0:
            report += f"⚠️  {len(drift_models)} MODEL(S) FLAGGED FOR RETRAINING (RMSE > threshold)\n\n"
            for idx, row in drift_models.iterrows():
                report += f"  • {row['ticker']:8} - RMSE: {row['metrics']['rmse']:.4f}\n"
        else:
            report += "✓ All models performing normally\n"
        
        report += f"""
───────────────────────────────────────────────────────────────────

PERFORMANCE SUMMARY
───────────────────────────────────────────────────────────────────
✓ Portfolio size:              {total_count} stocks
✓ Stable stocks:               {stable_count} ({stable_count/total_count*100:.1f}%)
✓ Volatile stocks:             {volatile_count} ({volatile_count/total_count*100:.1f}%)
✓ Average RMSE:                {rmse_stats['mean']:.4f}
✓ Average MAE:                 {mae_stats['mean']:.4f}
✓ Average MPE:                 {mpe_stats['mean']:.4f}%
✓ Models needing attention:    {len(drift_models)}

Report Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
───────────────────────────────────────────────────────────────────
"""
        
        return report
    
    def save_report(
        self,
        report: str,
        date: str = None
    ) -> Path:
        """
        Save report to file.
        
        Args:
            report: Report text
            date: Report date (default: today)
        
        Returns:
            Path to saved report
        """
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")
        
        report_path = self.report_dir / f"{date}_monitoring_report.txt"
        
        with open(report_path, 'w') as f:
            f.write(report)
        
        return report_path
    
    def generate_summary_csv(
        self,
        results_df: pd.DataFrame,
        date: str = None
    ) -> Path:
        """
        Save results as CSV for analysis.
        """
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")
        
        csv_path = self.report_dir / f"{date}_classification_results.csv"
        results_df.to_csv(csv_path, index=False)
        
        return csv_path


def example_daily_monitoring():
    """
    Example of daily monitoring workflow.
    """
    from pathlib import Path
    import glob
    
    print(f"\n{'='*70}")
    print("AUTOMATED MODEL MONITORING - EXAMPLE RUN")
    print(f"{'='*70}\n")
    
    # Setup
    monitoring = AutomatedModelMonitoring()
    data_dir = Path('.')
    
    # Find available CSV files
    csv_files = glob.glob('*.csv')
    tickers = [f.replace('.csv', '') for f in csv_files]
    
    if not tickers:
        print("No CSV files found. Creating example report with synthetic data...")
        
        # Create synthetic results for demonstration
        example_results = [
            {
                'ticker': 'CRWD',
                'classification': 'STABLE',
                'model': 'ARIMA(3,1,2)',
                'arch_lm_statistic': 3.31,
                'arch_p_value': 0.973,
                'arima_order': (3, 1, 2),
                'garch_order': None,
                'n_observations': 297,
                'n_train': 282,
                'n_test': 15,
                'metrics': {'me': 0.856, 'rmse': 10.66, 'mae': 8.33, 'mpe': 0.15}
            },
            {
                'ticker': 'CLSK',
                'classification': 'HIGH_VOLATILITY',
                'model': 'ARIMA(0,1,3)-GARCH(1,2)',
                'arch_lm_statistic': 350.01,
                'arch_p_value': 0.000,
                'arima_order': (0, 1, 3),
                'garch_order': (1, 2),
                'n_observations': 1458,
                'n_train': 1443,
                'n_test': 15,
                'metrics': {'me': 3.68, 'rmse': 4.19, 'mae': 3.68, 'mpe': 18.36}
            }
        ]
        
        results_df = pd.DataFrame(example_results)
        
    else:
        print(f"Found {len(tickers)} CSV files: {tickers}")
        results_df = monitoring.run_daily_classification(tickers, data_dir)
    
    if results_df.empty:
        print("No results to report")
        return
    
    # Generate report
    report = monitoring.generate_daily_report(results_df)
    print(report)
    
    # Save outputs
    report_path = monitoring.save_report(report)
    csv_path = monitoring.generate_summary_csv(results_df)
    
    print(f"\n✓ Report saved to: {report_path}")
    print(f"✓ CSV saved to: {csv_path}")
    
    return results_df


if __name__ == "__main__":
    example_daily_monitoring()
