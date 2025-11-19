#!/usr/bin/env python3
"""
NaN Feature Diagnostics - Monitor NaN patterns in feature engineering

Run this after feature engineering to identify NaN patterns before imputation.
Helps debug high NaN% warnings in moving averages and volume features.

Usage:
    python3 scripts/diagnose_nan_features.py
"""

import sys
sys.path.insert(0, '.')

import pandas as pd
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

# Create outputs directory
OUTPUT_DIR = Path("outputs/nan_diagnostics")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def diagnose_nan_features(df_features: pd.DataFrame, 
                          columns_to_report: list = None,
                          save_plot: bool = True) -> pd.DataFrame:
    """Analyze and report NaN patterns in feature DataFrame."""
    
    if df_features is None or df_features.empty:
        print("⚠️  Empty DataFrame provided")
        return pd.DataFrame()
    
    total_rows = len(df_features)
    
    # Auto-detect columns with NaNs if not specified
    if columns_to_report is None:
        columns_with_nans = df_features.columns[df_features.isna().any()].tolist()
        if not columns_with_nans:
            print("✅ No NaN values found in any column!")
            return pd.DataFrame()
        columns_to_report = columns_with_nans
    
    # Filter to only columns that exist and have NaNs
    valid_columns = [col for col in columns_to_report 
                     if col in df_features.columns and df_features[col].isna().any()]
    
    if not valid_columns:
        print("✅ No NaN values in specified columns")
        return pd.DataFrame()
    
    # Report NaN counts and percentage per column
    nan_summary = {}
    for col in valid_columns:
        nan_count = df_features[col].isna().sum()
        nan_pct = nan_count / total_rows * 100
        first_valid_idx = df_features[col].first_valid_index()
        nan_summary[col] = {
            "NaN Count": nan_count,
            "NaN %": f"{nan_pct:.2f}%",
            "First Valid Row": first_valid_idx if first_valid_idx is not None else "None"
        }
    
    # Create report DataFrame
    nan_report_df = pd.DataFrame.from_dict(nan_summary, orient='index')
    
    # Print report
    print("="*80)
    print("NaN VALUE SUMMARY FOR KEY FEATURES")
    print("="*80)
    print(f"Total Rows: {total_rows}")
    print(f"Columns with NaNs: {len(valid_columns)}")
    print("")
    print(nan_report_df.to_string())
    print("="*80)
    
    # Visualize NaN pattern
    if save_plot:
        plt.figure(figsize=(12, max(4, len(valid_columns) * 0.3)))
        
        sns.heatmap(
            df_features[valid_columns].isna().transpose(),
            cbar=True,
            cmap="RdYlGn_r",
            linewidths=0.1,
            cbar_kws={'label': 'Missing Data'}
        )
        
        plt.title("NaN Distribution Pattern - Feature Engineering Pipeline", 
                  fontsize=14, fontweight='bold')
        plt.xlabel("Row Index", fontsize=12)
        plt.ylabel("Features", fontsize=12)
        plt.tight_layout()
        
        timestamp = pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")
        plot_path = OUTPUT_DIR / f"nan_pattern_{timestamp}.png"
        plt.savefig(plot_path, dpi=150, bbox_inches='tight')
        print(f"\n📊 Visualization saved: {plot_path}")
        plt.close()
    
    return nan_report_df


def main():
    """Example usage: Load features and diagnose NaN patterns."""
    print("🔍 NaN Feature Diagnostics Tool\n")
    
    try:
        from main_production_system.dashboard.core.data_pipeline import get_data_and_features
        
        symbol = 'AAPL'
        timeframe = '1h'
        days = 90
        
        print(f"Fetching {symbol} ({timeframe}) for last {days} days...")
        df_raw, df_features = get_data_and_features(symbol, timeframe, days)
        
        print(f"✅ Loaded {len(df_features)} rows with {len(df_features.columns)} features\n")
        
        # Key columns to monitor
        columns_to_report = [
            "close_ma_50",
            "close_std_50",
            "volume_ma_50",
            "close_ma_200",
            "close_ema_50",
            "close_macd",
            "close_macd_signal",
            "RSI",
            "SuperTrend"
        ]
        
        report = diagnose_nan_features(df_features, columns_to_report, save_plot=True)
        
        if not report.empty:
            print("\n📋 INTERPRETATION:")
            print("─"*80)
            print("• High NaN% (>20%) typically indicates:")
            print("  - Long lookback windows (e.g., MA-50, MA-200)")
            print("  - Insufficient data for indicator warmup")
            print("  - Expected behavior for rolling calculations")
            print("")
            print("• NaNs concentrated at start = Normal warmup period ✅")
            print("• Scattered NaNs throughout = Potential data quality issue ⚠️")
            print("─"*80)
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
