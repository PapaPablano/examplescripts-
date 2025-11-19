#!/usr/bin/env python3
"""
Enhanced Stock Forecasting with Dynamic Data Loading
=====================================================

This script demonstrates the enhanced forecasting visualization that's now 
integrated into the dashboard. It can be run for any stock with API data.

Usage:
    python scripts/plot_stock_enhanced.py CRWD --timeframe 4h
    python scripts/plot_stock_enhanced.py AAPL --timeframe daily
    python scripts/plot_stock_enhanced.py CLSK --timeframe 1h --csv "path/to/data.csv"
"""

import argparse
import sys
from pathlib import Path
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from option_analysis.data_leakage_prevention import DataLeakagePrevention
from xgboost import XGBRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def load_data(symbol: str, csv_path: str | None = None, timeframe: str = "4h") -> pd.DataFrame:
    """
    Load stock data from CSV file or search for existing files.
    
    Args:
        symbol: Stock ticker symbol
        csv_path: Optional explicit path to CSV file
        timeframe: Timeframe identifier (4h, 1h, daily, etc.)
    
    Returns:
        DataFrame with OHLCV data
    """
    if csv_path:
        # Use provided CSV path
        df = pd.read_csv(csv_path)
    else:
        # Search for data files matching symbol and timeframe
        project_root = Path(__file__).parent.parent
        
        # Try different naming patterns
        patterns = [
            f"NASDAQ_{symbol}, {timeframe}*.csv",
            f"{symbol}_{timeframe}*.csv",
            f"NASDAQ_{symbol}*.csv",
            f"{symbol}*.csv",
        ]
        
        csv_file = None
        for pattern in patterns:
            matches = list(project_root.glob(pattern))
            if matches:
                csv_file = matches[0]
                break
        
        if not csv_file:
            raise FileNotFoundError(
                f"No CSV file found for {symbol} with timeframe {timeframe}. "
                f"Searched patterns: {patterns}"
            )
        
        print(f"📊 Loading data from: {csv_file.name}")
        df = pd.read_csv(csv_file)
    
    # Normalize column names
    df.columns = df.columns.str.lower()
    
    # Handle timestamp column
    if 'time' in df.columns:
        df = df.rename(columns={'time': 'timestamp'})
    
    # Convert timestamp
    if df['timestamp'].dtype in ['int64', 'float64']:
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='s')
    else:
        df['timestamp'] = pd.to_datetime(df['timestamp'])
    
    # Create target
    df['target'] = df['close'].shift(-1).ffill()
    
    return df


def generate_features(df: pd.DataFrame, timeframe: str = "4h") -> pd.DataFrame:
    """
    Generate features with timeframe-conditional SuperTrend AI.
    
    Args:
        df: Input DataFrame
        timeframe: Timeframe for auto-detection
    
    Returns:
        DataFrame with engineered features
    """
    dlp = DataLeakagePrevention(timestamp_col='timestamp', target_col='target')
    
    # Use timeframe-conditional integration
    features = dlp.create_forward_only_features(
        df,
        price_col='close',
        volume_col='volume',
        timeframe=timeframe  # Auto-detects SuperTrend AI usage
    )
    
    return features


def train_model(df: pd.DataFrame, features: pd.DataFrame, test_ratio: float = 0.2):
    """
    Train XGBoost model and generate predictions.
    
    Returns:
        Tuple of (model, predictions_df, metrics_dict, feature_importance_df)
    """
    # Select engineered features only
    feature_cols = [col for col in features.columns if col not in ['timestamp', 'target']]
    engineered_features = [col for col in feature_cols if col.startswith(('close_', 'volume_'))]
    
    X = features[engineered_features]
    y = df['target']
    
    # Remove NaN rows
    valid_idx = ~(X.isna().any(axis=1) | y.isna())
    X_valid, y_valid = X[valid_idx], y[valid_idx]
    timestamps_valid = df.loc[valid_idx, 'timestamp']
    
    # Train/test split
    split_idx = int(len(X_valid) * (1 - test_ratio))
    X_train, X_test = X_valid.iloc[:split_idx], X_valid.iloc[split_idx:]
    y_train, y_test = y_valid.iloc[:split_idx], y_valid.iloc[split_idx:]
    timestamps_test = timestamps_valid.iloc[split_idx:]
    
    # Train model with optimized parameters
    model = XGBRegressor(
        n_estimators=200,
        max_depth=10,
        learning_rate=0.15,
        min_child_weight=3,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=42
    )
    model.fit(X_train, y_train)
    
    # Predictions
    y_pred = model.predict(X_test)
    
    # Calculate metrics
    mae = mean_absolute_error(y_test, y_pred)
    rmse = np.sqrt(mean_squared_error(y_test, y_pred))
    r2 = r2_score(y_test, y_pred)
    mape = np.mean(np.abs((y_test - y_pred) / y_test)) * 100
    
    metrics = {
        'mae': mae,
        'rmse': rmse,
        'r2': r2,
        'mape': mape,
    }
    
    # Create predictions DataFrame
    predictions_df = pd.DataFrame({
        'timestamp': timestamps_test.values,
        'actual': y_test.values,
        'predicted': y_pred
    })
    
    # Extract feature importance
    importance_df = pd.DataFrame({
        'feature': engineered_features,
        'importance': model.feature_importances_
    }).sort_values('importance', ascending=False)
    
    return model, predictions_df, metrics, importance_df


def plot_enhanced_predictions(predictions_df: pd.DataFrame, metrics: dict, symbol: str) -> go.Figure:
    """Create enhanced prediction visualization."""
    fig = go.Figure()
    
    # Actual values
    fig.add_trace(
        go.Scatter(
            x=predictions_df['timestamp'],
            y=predictions_df['actual'],
            name='Actual Price',
            line=dict(color='#10b981', width=2),
            mode='lines',
        )
    )
    
    # Predicted values
    fig.add_trace(
        go.Scatter(
            x=predictions_df['timestamp'],
            y=predictions_df['predicted'],
            name='XGBoost Prediction',
            line=dict(color='#f97316', width=2, dash='dash'),
            mode='lines',
        )
    )
    
    # Confidence band
    residuals = predictions_df['actual'] - predictions_df['predicted']
    std_residual = residuals.std()
    
    fig.add_trace(
        go.Scatter(
            x=pd.concat([predictions_df['timestamp'], predictions_df['timestamp'].iloc[::-1]]),
            y=pd.concat([
                predictions_df['predicted'] + std_residual,
                (predictions_df['predicted'] - std_residual).iloc[::-1],
            ]),
            fill='toself',
            fillcolor='rgba(249,115,22,0.1)',
            line=dict(color='rgba(0,0,0,0)'),
            name='±1σ Prediction Band',
            showlegend=True,
        )
    )
    
    # Add metrics annotation
    annotation_text = (
        f"<b>{symbol} Model Performance</b><br>"
        f"MAE: {metrics['mae']:.2f}<br>"
        f"RMSE: {metrics['rmse']:.2f}<br>"
        f"R²: {metrics['r2']:.4f}<br>"
        f"MAPE: {metrics['mape']:.2f}%"
    )
    
    fig.add_annotation(
        text=annotation_text,
        xref='paper', yref='paper',
        x=0.02, y=0.98,
        showarrow=False,
        bgcolor='rgba(255,255,255,0.9)',
        bordercolor='#e5e7eb',
        borderwidth=1,
        font=dict(size=12),
        align='left',
        xanchor='left',
        yanchor='top',
    )
    
    fig.update_layout(
        title=f'{symbol} Enhanced XGBoost Predictions with Confidence Bands',
        xaxis_title='Date',
        yaxis_title='Price ($)',
        hovermode='x unified',
        height=600,
    )
    
    return fig


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description='Enhanced stock forecasting with dynamic data loading')
    parser.add_argument('symbol', type=str, help='Stock ticker symbol (e.g., CRWD, AAPL)')
    parser.add_argument('--timeframe', type=str, default='4h', help='Timeframe (4h, 1h, daily, etc.)')
    parser.add_argument('--csv', type=str, help='Path to CSV file (optional, will auto-search if not provided)')
    parser.add_argument('--test-ratio', type=float, default=0.2, help='Test set ratio (default: 0.2)')
    parser.add_argument('--output', type=str, help='Output file for predictions CSV')
    parser.add_argument('--show-plot', action='store_true', help='Display interactive plot')
    
    args = parser.parse_args()
    
    print(f"🚀 Enhanced Forecasting for {args.symbol}")
    print(f"   Timeframe: {args.timeframe}")
    print("=" * 60)
    
    # Load data
    try:
        df = load_data(args.symbol, args.csv, args.timeframe)
        print(f"✅ Loaded {len(df)} rows of data")
        print(f"   Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
    except Exception as e:
        print(f"❌ Failed to load data: {e}")
        return 1
    
    # Generate features
    print("\n📊 Generating features with timeframe-conditional SuperTrend AI...")
    features = generate_features(df, args.timeframe)
    engineered_count = len([c for c in features.columns if c.startswith('close_')])
    supertrend_count = len([c for c in features.columns if 'supertrend' in c or 'trend_flag' in c or 'perf_ama' in c])
    print(f"   Engineered features: {engineered_count}")
    print(f"   SuperTrend AI features: {supertrend_count}")
    
    # Train model
    print("\n🤖 Training XGBoost model...")
    model, predictions_df, metrics, importance_df = train_model(df, features, args.test_ratio)
    
    # Display results
    print("\n📈 Model Performance:")
    print(f"   MAE:  {metrics['mae']:.2f}")
    print(f"   RMSE: {metrics['rmse']:.2f}")
    print(f"   R²:   {metrics['r2']:.4f}")
    print(f"   MAPE: {metrics['mape']:.2f}%")
    
    print("\n🎯 Top 10 Most Important Features:")
    for idx, row in importance_df.head(10).iterrows():
        print(f"   {row['feature']}: {row['importance']:.4f}")
    
    # Check for SuperTrend AI in top features
    st_features = importance_df.head(10)[
        importance_df.head(10)['feature'].str.contains('supertrend|trend_flag|perf_ama|perf_index', case=False, na=False)
    ]
    if not st_features.empty:
        print(f"\n✅ {len(st_features)} SuperTrend AI features in top 10!")
    
    # Save predictions
    if args.output:
        predictions_df.to_csv(args.output, index=False)
        print(f"\n💾 Saved predictions to: {args.output}")
    else:
        output_file = f"{args.symbol}_{args.timeframe}_enhanced_predictions.csv"
        predictions_df.to_csv(output_file, index=False)
        print(f"\n💾 Saved predictions to: {output_file}")
    
    # Create and show/save plot
    fig = plot_enhanced_predictions(predictions_df, metrics, args.symbol)
    
    if args.show_plot:
        print("\n🌐 Opening interactive plot in browser...")
        fig.show()
    else:
        plot_file = f"{args.symbol}_{args.timeframe}_enhanced_forecast.html"
        fig.write_html(plot_file)
        print(f"📊 Saved interactive plot to: {plot_file}")
    
    print("\n✅ Complete!")
    return 0


if __name__ == '__main__':
    sys.exit(main())
