"""
Generate diagnostic reports matching the study's output format.
"""

import pandas as pd
import matplotlib.pyplot as plt
from typing import Dict, Any


def generate_study_report(
    adf_result: dict,
    arima_order: tuple,
    arch_result: dict,
    garch_order: tuple,
    forecast_metrics: dict,
    output_path: str = "study_report.txt"
) -> None:
    """
    Generate a text report matching the study's presentation.
    """
    
    report = []
    report.append("=" * 70)
    report.append("ARIMA-GARCH STOCK PREDICTION ANALYSIS")
    report.append("Following methodology from: Stock Closing Price Prediction")
    report.append("=" * 70)
    
    report.append("\n1. STATIONARITY TEST (ADF)")
    report.append("-" * 70)
    report.append(f"Test Statistic:    {adf_result['test_statistic']:.6f}")
    report.append(f"P-value:           {adf_result['p_value']:.6f}")
    report.append(f"Conclusion:        {adf_result['conclusion']}")
    
    report.append("\n2. MODEL SPECIFICATION")
    report.append("-" * 70)
    report.append(f"ARIMA Order:       {arima_order}")
    report.append(f"GARCH Order:       {garch_order}")
    
    report.append("\n3. ARCH EFFECT TEST")
    report.append("-" * 70)
    report.append(f"LM Statistic:      {arch_result['lm_statistic']:.4f}")
    report.append(f"P-value:           {arch_result['p_value']:.6f}")
    report.append(f"ARCH Effects:      {'Yes' if arch_result['arch_effects'] else 'No'}")
    
    report.append("\n4. FORECAST ACCURACY")
    report.append("-" * 70)
    report.append(f"ME (Mean Error):                {forecast_metrics['me']:.6f}")
    report.append(f"RMSE (Root Mean Squared Error): {forecast_metrics['rmse']:.6f}")
    report.append(f"MAE (Mean Absolute Error):      {forecast_metrics['mae']:.6f}")
    report.append(f"MPE (Mean Percentage Error):    {forecast_metrics['mpe']:.4f}%")
    
    report.append("\n" + "=" * 70)
    report.append("END OF REPORT")
    report.append("=" * 70)
    
    report_text = "\n".join(report)
    
    with open(output_path, 'w') as f:
        f.write(report_text)
    
    print(report_text)
    print(f"\n✓ Report saved to {output_path}")
