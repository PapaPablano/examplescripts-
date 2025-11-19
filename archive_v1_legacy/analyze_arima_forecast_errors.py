"""
Analyze out-of-sample ARIMA forecast errors against actuals.
Generates metrics (ME, RMSE, MAE, MPE) and visualization.
"""

from __future__ import annotations

import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf

warnings.filterwarnings('ignore')


def load_and_split_data(csv_path: Path, test_size: int = 15) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Load data and split into train/test."""
    df = pd.read_csv(csv_path)
    
    if 'timestamp' in df.columns:
        df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True)
    elif 'time' in df.columns:
        df['timestamp'] = pd.to_datetime(df['time'], unit='s', utc=True)
    
    df = df.sort_values('timestamp')
    prices = df['close'].astype(float)
    
    # Split
    train_size = len(prices) - test_size
    train = prices.iloc[:train_size]
    test = prices.iloc[train_size:]
    full_series = prices
    
    return full_series, train, test


def fit_arima_and_forecast(train: pd.Series, test: pd.Series, arima_order: tuple[int, int, int]) -> dict:
    """
    Fit ARIMA on training set and generate out-of-sample forecasts.
    Returns one-step-ahead forecasts for the test period.
    """
    print(f"\n=== ARIMA({arima_order[0]},{arima_order[1]},{arima_order[2]}) Forecast ===\n")
    
    # Fit on full training set
    model = ARIMA(train, order=arima_order)
    fitted = model.fit()
    
    print(f"Model AIC: {fitted.aic:.4f}")
    print(f"Model BIC: {fitted.bic:.4f}")
    
    # Generate one-step-ahead forecasts for test period
    # This is more realistic: forecast is made using data up to t-1
    forecast_list = []
    
    # Start with training data
    current_train = train.copy()
    
    for i in range(len(test)):
        # Fit model on current training set
        temp_model = ARIMA(current_train, order=arima_order)
        temp_fitted = temp_model.fit()
        
        # Forecast one step ahead
        forecast = temp_fitted.get_forecast(steps=1)
        forecast_value = forecast.predicted_mean.values[0]
        forecast_list.append(forecast_value)
        
        # Add actual test value to training set for next iteration (recursive)
        current_train = pd.concat([current_train, pd.Series([test.iloc[i]], index=[test.index[i]])])
    
    forecast_series = pd.Series(forecast_list, index=test.index)
    
    return {
        'forecasts': forecast_series,
        'actuals': test,
        'model': fitted
    }


def compute_error_metrics(actuals: pd.Series, forecasts: pd.Series) -> dict:
    """Compute study-compliant metrics: ME, RMSE, MAE, MPE."""
    errors = actuals.values - forecasts.values
    
    me = float(np.mean(errors))
    rmse = float(np.sqrt(np.mean(errors ** 2)))
    mae = float(np.mean(np.abs(errors)))
    
    # MPE: can be positive or negative
    mpe = float(np.mean((errors / actuals.values) * 100))
    
    # MAPE for reference (always positive)
    mape = float(np.mean(np.abs(errors / actuals.values)) * 100)
    
    return {
        'ME': me,
        'RMSE': rmse,
        'MAE': mae,
        'MPE': mpe,
        'MAPE': mape
    }


def create_forecast_dataframe(actuals: pd.Series, forecasts: pd.Series) -> pd.DataFrame:
    """Create detailed forecast vs actual comparison table."""
    errors = actuals.values - forecasts.values
    abs_errors = np.abs(errors)
    pct_errors = (errors / actuals.values) * 100
    
    df = pd.DataFrame({
        'Date': actuals.index,
        'Actual': actuals.values,
        'Forecast': forecasts.values,
        'Error': errors,
        'Abs_Error': abs_errors,
        'Pct_Error': pct_errors
    })
    
    return df


def visualize_forecast(full_series: pd.Series, train: pd.Series, test: pd.Series, 
                       forecasts: pd.Series, metrics: dict, output_path: Path = Path("arima_forecast_analysis.png")) -> None:
    """Create comprehensive forecast visualization."""
    
    fig, axes = plt.subplots(2, 2, figsize=(15, 10))
    fig.suptitle('ARIMA Out-of-Sample Forecast Analysis', fontsize=14, fontweight='bold')
    
    # Plot 1: Full series with train/test split
    ax = axes[0, 0]
    ax.plot(train.index, train.values, label='Training Set', color='blue', linewidth=1.5)
    ax.plot(test.index, test.values, label='Test Set (Actual)', color='green', linewidth=2, marker='o')
    ax.plot(test.index, forecasts.values, label='ARIMA Forecast', color='red', linewidth=2, linestyle='--', marker='s')
    ax.set_title('ARIMA Forecast vs Actual (Test Set)')
    ax.set_xlabel('Date')
    ax.set_ylabel('Price ($)')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # Plot 2: Errors over time
    ax = axes[0, 1]
    errors = test.values - forecasts.values
    colors = ['red' if e < 0 else 'green' for e in errors]
    ax.bar(range(len(errors)), errors, color=colors, alpha=0.7)
    ax.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
    ax.axhline(y=np.mean(errors), color='orange', linestyle='--', linewidth=2, label=f"ME = {np.mean(errors):.4f}")
    ax.set_title('Forecast Errors Over Test Period')
    ax.set_xlabel('Test Period (Days)')
    ax.set_ylabel('Error (Actual - Forecast)')
    ax.legend()
    ax.grid(True, alpha=0.3, axis='y')
    
    # Plot 3: Error distribution
    ax = axes[1, 0]
    ax.hist(errors, bins=10, color='skyblue', edgecolor='black', alpha=0.7)
    ax.axvline(x=np.mean(errors), color='red', linestyle='--', linewidth=2, label=f'Mean Error = {np.mean(errors):.4f}')
    ax.axvline(x=0, color='black', linestyle='-', linewidth=1)
    ax.set_title('Distribution of Forecast Errors')
    ax.set_xlabel('Error ($)')
    ax.set_ylabel('Frequency')
    ax.legend()
    ax.grid(True, alpha=0.3, axis='y')
    
    # Plot 4: Metrics summary table
    ax = axes[1, 1]
    ax.axis('off')
    
    # Create table
    table_data = [
        ['ME (Mean Error)', f"{metrics['ME']:.6f}"],
        ['RMSE', f"{metrics['RMSE']:.6f}"],
        ['MAE', f"{metrics['MAE']:.6f}"],
        ['MPE (%)', f"{metrics['MPE']:.4f}%"],
        ['MAPE (%)', f"{metrics['MAPE']:.4f}%"],
        ['', ''],
        ['Avg Actual Price', f"${np.mean(test.values):.2f}"],
        ['Avg Forecast Price', f"${np.mean(forecasts.values):.2f}"],
        ['RMSE as % of Mean', f"{(metrics['RMSE'] / np.mean(test.values)) * 100:.2f}%"],
    ]
    
    table = ax.table(cellText=table_data, colLabels=['Metric', 'Value'],
                     cellLoc='left', loc='center', bbox=[0, 0, 1, 1])
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1, 2)
    
    # Style header
    for i in range(2):
        table[(0, i)].set_facecolor('#40466e')
        table[(0, i)].set_text_props(weight='bold', color='white')
    
    ax.set_title('Forecast Accuracy Metrics', fontweight='bold', pad=20)
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    print(f"\n✓ Forecast visualization saved to {output_path}")
    plt.close()


def assess_forecast_quality(metrics: dict, test: pd.Series, forecasts: pd.Series) -> str:
    """
    Provide qualitative assessment of forecast performance.
    """
    rmse_pct = (metrics['RMSE'] / np.mean(test.values)) * 100
    
    assessment = "\n=== FORECAST QUALITY ASSESSMENT ===\n"
    
    # RMSE assessment
    if rmse_pct < 2:
        assessment += "✓ EXCELLENT: RMSE < 2% of mean price\n"
    elif rmse_pct < 5:
        assessment += "✓ GOOD: RMSE 2-5% of mean price\n"
    elif rmse_pct < 10:
        assessment += "⚠ FAIR: RMSE 5-10% of mean price\n"
    else:
        assessment += "✗ POOR: RMSE > 10% of mean price\n"
    
    # Bias assessment
    if abs(metrics['ME']) < metrics['MAE'] * 0.1:
        assessment += "✓ UNBIASED: Mean error is small relative to MAE\n"
    elif metrics['ME'] > 0:
        assessment += "⚠ BULLISH BIAS: Model tends to overforecast\n"
    else:
        assessment += "⚠ BEARISH BIAS: Model tends to underforecast\n"
    
    # Directional accuracy (rough estimate)
    errors = test.values - forecasts.values
    sign_accuracy = np.sum(np.sign(errors[:-1]) == np.sign(np.diff(test.values))) / (len(test) - 1) * 100
    
    assessment += f"\nDirectional Accuracy: {sign_accuracy:.1f}%\n"
    
    if sign_accuracy > 60:
        assessment += "✓ Model captures trend direction well\n"
    elif sign_accuracy > 50:
        assessment += "⚠ Model direction prediction slightly better than random\n"
    else:
        assessment += "✗ Model struggles with trend direction\n"
    
    return assessment


def main():
    """Main analysis workflow."""
    
    # Load data
    csv_path = Path("CRWD_daily.csv")
    if not csv_path.exists():
        print(f"Error: {csv_path} not found")
        return
    
    print("Loading and splitting data...")
    full_series, train, test = load_and_split_data(csv_path, test_size=15)
    
    print(f"Total observations: {len(full_series)}")
    print(f"Training set: {len(train)} observations")
    print(f"Test set: {len(test)} observations")
    print(f"Date range: {full_series.index[0]} to {full_series.index[-1]}")
    
    # Fit ARIMA and forecast (using order from previous study run)
    forecast_result = fit_arima_and_forecast(train, test, arima_order=(3, 1, 2))
    
    # Compute metrics
    metrics = compute_error_metrics(forecast_result['actuals'], forecast_result['forecasts'])
    
    print("\n" + "="*60)
    print("FORECAST ACCURACY METRICS")
    print("="*60)
    print(f"ME (Mean Error):              {metrics['ME']:>10.6f}")
    print(f"RMSE (Root Mean Squared):     {metrics['RMSE']:>10.6f}")
    print(f"MAE (Mean Absolute Error):    {metrics['MAE']:>10.6f}")
    print(f"MPE (Mean Percentage Error):  {metrics['MPE']:>10.4f}%")
    print(f"MAPE (Mean Abs % Error):      {metrics['MAPE']:>10.4f}%")
    print(f"\nRMSE as % of mean price:      {(metrics['RMSE'] / np.mean(test.values)) * 100:>10.2f}%")
    print("="*60)
    
    # Create detailed comparison table
    comparison_df = create_forecast_dataframe(forecast_result['actuals'], forecast_result['forecasts'])
    
    print("\nDetailed Forecast vs Actual:")
    print(comparison_df.to_string(index=False))
    
    # Save comparison table
    csv_output = Path("arima_forecast_comparison.csv")
    comparison_df.to_csv(csv_output, index=False)
    print(f"\n✓ Forecast comparison saved to {csv_output}")
    
    # Assess quality
    assessment = assess_forecast_quality(metrics, test, forecast_result['forecasts'])
    print(assessment)
    
    # Visualize
    visualize_forecast(full_series, train, test, forecast_result['forecasts'], metrics)
    
    # Identify problem areas
    print("\n=== PROBLEM AREAS & TURNING POINTS ===\n")
    
    errors = test.values - forecast_result['forecasts'].values
    abs_errors = np.abs(errors)
    
    # Largest errors
    largest_error_idx = np.argsort(abs_errors)[-3:][::-1]
    print("Top 3 largest forecast errors:")
    for i, idx in enumerate(largest_error_idx, 1):
        print(f"  {i}. Day {idx}: Actual={test.iloc[idx]:.2f}, "
              f"Forecast={forecast_result['forecasts'].iloc[idx]:.2f}, "
              f"Error={errors[idx]:.2f} ({(errors[idx]/test.iloc[idx])*100:.2f}%)")
    
    # Volatility shocks
    price_changes = np.diff(test.values)
    vol_shock_idx = np.argsort(np.abs(price_changes))[-2:][::-1]
    print("\nTop 2 turning points (largest price moves):")
    for i, idx in enumerate(vol_shock_idx, 1):
        actual_move = price_changes[idx]
        forecast_move = forecast_result['forecasts'].iloc[idx+1] - forecast_result['forecasts'].iloc[idx]
        print(f"  {i}. Day {idx}->{idx+1}: Actual move={actual_move:.2f}, "
              f"Forecast move={forecast_move:.2f}, "
              f"Miss={abs(actual_move - forecast_move):.2f}")
    
    print("\n" + "="*60)
    print("✓ Analysis complete!")
    print("="*60)


if __name__ == "__main__":
    main()
