"""Streamlit dashboard for running the option analysis pipeline interactively."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Fix Python path - remove conflicting installations
current_dir = Path(__file__).parent.parent.absolute()
sys.path = [p for p in sys.path if 'ml_analysis_platform-1' not in p]
sys.path.insert(0, str(current_dir))
sys.path.insert(0, str(current_dir / 'src'))
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from option_analysis.cache import FileCacheBackend
from option_analysis.config import AppConfig
from option_analysis.data_collection import TimeframeCollector
from option_analysis.data_fetching import HistoricalDataFetcher
from option_analysis.data_leakage_prevention import DataLeakagePrevention
from option_analysis.data_providers import (
    AlphaVantageProvider, 
    StaticDataProvider, 
    AlphaVantageClient, 
    AlphaConfig,
    PolygonProvider,
    DataProviderManager
)
from option_analysis.feature_engineering import FeatureEngineer
from option_analysis.forecasting import ARIMAGARCHForecaster, ARIMAGARCHOptimizer, OptimizationReport, WalkForwardMetrics
from option_analysis.modeling import ModelTrainer
from option_analysis.pipeline import OptionPipeline
from option_analysis.trend_based_predictions import (
    display_forecast_summary,
    generate_summary_report,
    plot_trend_analysis,
)

# Import production modules if available
try:
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from production_stock_classifier import ProductionStockClassifier
    CLASSIFIER_AVAILABLE = True
except ImportError:
    CLASSIFIER_AVAILABLE = False


REQUIRED_COLUMNS = {"timestamp", "open", "high", "low", "close"}


# ============================================================================
# SESSION STATE MANAGEMENT & CALLBACKS
# ============================================================================

# Standardized interval options for all providers
STANDARD_INTERVALS = {
    'intraday': ['1min', '5min', '15min', '30min', '60min', '4h'],
    'daily_plus': ['1d', '1wk', '1mo'],
    'all': ['1min', '5min', '15min', '30min', '60min', '4h', '1d', '1wk', '1mo']
}

# Provider-specific interval support
PROVIDER_INTERVALS = {
    'Polygon API': ['1min', '5min', '15min', '30min', '60min', '4h', '1d'],  # Polygon supports up to daily
    'Alpha Vantage API': ['1min', '5min', '15min', '30min', '60min', '4h', '1d'],  # Alpha Vantage intraday + daily
    'Yahoo Finance': ['1min', '5min', '15min', '30min', '60min', '4h', '1d', '1wk', '1mo'],  # Yahoo supports all
    'Auto': ['1min', '5min', '15min', '30min', '60min', '4h', '1d'],  # Auto mode uses common intervals
    'Synthetic sample': ['15min', '30min', '60min', '4h', '1d'],  # Synthetic limited intervals
    'Uploaded CSV': ['1min', '5min', '15min', '30min', '60min', '4h', '1d']  # CSV depends on data
}


def init_session_state():
    """Initialize all session state variables for dashboard persistence"""
    
    if 'active_symbol' not in st.session_state:
        st.session_state.active_symbol = 'AAPL'
    
    if 'watchlist' not in st.session_state:
        st.session_state.watchlist = ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA']
    
    if 'chart_type' not in st.session_state:
        st.session_state.chart_type = 'Candlestick'
    
    if 'time_range' not in st.session_state:
        st.session_state.time_range = '1M'
    
    if 'theme' not in st.session_state:
        st.session_state.theme = 'dark'
    
    if 'data_cache' not in st.session_state:
        st.session_state.data_cache = {}
    
    if 'last_update' not in st.session_state:
        st.session_state.last_update = None
    
    if 'show_indicators' not in st.session_state:
        st.session_state.show_indicators = ['SuperTrend AI', 'SuperTrend Bands']


def update_symbol():
    """Callback when user selects new symbol"""
    if 'symbol_input' in st.session_state:
        st.session_state.active_symbol = st.session_state.symbol_input.upper()
        st.session_state.last_update = datetime.now()


def add_to_watchlist():
    """Callback to add current symbol to watchlist"""
    symbol = st.session_state.active_symbol
    if symbol not in st.session_state.watchlist:
        st.session_state.watchlist.append(symbol)
        st.success(f"✅ Added {symbol} to watchlist")
    else:
        st.info(f"ℹ️ {symbol} already in watchlist")


def remove_from_watchlist(symbol):
    """Callback to remove symbol from watchlist"""
    if symbol in st.session_state.watchlist:
        st.session_state.watchlist.remove(symbol)
        if st.session_state.active_symbol == symbol and len(st.session_state.watchlist) > 0:
            st.session_state.active_symbol = st.session_state.watchlist[0]
        st.rerun()


def manual_refresh():
    """Manual refresh callback - clears cache"""
    st.session_state.last_update = datetime.now()
    st.session_state.data_cache = {}


# ============================================================================
# TECHNICAL INDICATORS CALCULATION
# ============================================================================

@st.cache_data(show_spinner=False)
def calculate_technical_indicators(data: pd.DataFrame) -> pd.DataFrame:
    """Calculate technical indicators with caching"""
    df = data.copy()
    
    # RSI (Relative Strength Index)
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['rsi'] = 100 - (100 / (1 + rs))
    
    # MACD (Moving Average Convergence Divergence)
    exp1 = df['close'].ewm(span=12, adjust=False).mean()
    exp2 = df['close'].ewm(span=26, adjust=False).mean()
    df['macd'] = exp1 - exp2
    df['macd_signal'] = df['macd'].ewm(span=9, adjust=False).mean()
    df['macd_hist'] = df['macd'] - df['macd_signal']
    
    # SuperTrend AI replaces Simple Moving Averages
    try:
        from option_analysis.supertrend_ai import SuperTrendAI
        st_ai = SuperTrendAI(
            df=df,
            atr_length=10,
            min_mult=1.0,
            max_mult=5.0,
            step=0.5,
            perf_alpha=0.1,  # Use direct alpha value (LuxAlgo standard)
            from_cluster='Best',
        )
        result_df, st_info = st_ai.calculate()
        
        # Extract SuperTrend AI features
        df['supertrend'] = result_df['supertrend']
        df['super_upper'] = result_df['upper_band']
        df['super_lower'] = result_df['lower_band']
        df['super_trend'] = result_df['trend']
        df['supertrend_factor'] = result_df['target_factor']
        df['perf_ama'] = result_df['perf_ama']
        df['supertrend_signal'] = result_df['signal']
        
        # Store cluster diagnostics in session state for dashboard display
        st.session_state.supertrend_info = st_info
        
    except Exception as e:
        # Fallback to basic bands if SuperTrend AI fails
        st.error(f"SuperTrend AI calculation failed: {e}")
        df['supertrend'] = df['close'].rolling(window=20).mean()
        df['super_upper'] = df['close'].rolling(window=20).mean() * 1.02
        df['super_lower'] = df['close'].rolling(window=20).mean() * 0.98
        df['super_trend'] = 0
        df['supertrend_factor'] = 0
        df['perf_ama'] = df['close'].rolling(window=20).mean()
        df['supertrend_signal'] = 0
    
    # Keep Exponential Moving Averages for backward compatibility (MACD uses them)
    df['ema_12'] = df['close'].ewm(span=12, adjust=False).mean()
    df['ema_26'] = df['close'].ewm(span=26, adjust=False).mean()
    
    # Bollinger Bands
    df['bb_middle'] = df['close'].rolling(window=20).mean()
    df['bb_std'] = df['close'].rolling(window=20).std()
    df['bb_upper'] = df['bb_middle'] + (df['bb_std'] * 2)
    df['bb_lower'] = df['bb_middle'] - (df['bb_std'] * 2)
    
    # Average True Range (ATR)
    high_low = df['high'] - df['low']
    high_close = np.abs(df['high'] - df['close'].shift())
    low_close = np.abs(df['low'] - df['close'].shift())
    ranges = pd.concat([high_low, high_close, low_close], axis=1)
    true_range = np.max(ranges, axis=1)
    df['atr'] = true_range.rolling(14).mean()
    
    return df


# ============================================================================
# ENHANCED PLOTLY CHARTS
# ============================================================================

def safe_chart_creation(chart_func, *args, **kwargs):
    """
    Safe wrapper for chart creation functions with comprehensive error handling.
    
    Args:
        chart_func: Chart creation function to wrap
        *args: Positional arguments for the chart function
        **kwargs: Keyword arguments for the chart function
    
    Returns:
        Plotly figure or fallback figure
    """
    try:
        return chart_func(*args, **kwargs)
    except Exception as e:
        print(f"Error in chart creation: {e}")
        # Create a simple fallback chart
        fallback_fig = go.Figure()
        fallback_fig.add_trace(go.Scatter(
            x=[0, 1, 2, 3, 4],
            y=[0, 1, 2, 1, 0],
            mode='lines',
            name='Fallback',
            line=dict(color='#2196f3', width=2)
        ))
        fallback_fig.update_layout(
            title="Chart Error - Fallback Display",
            height=400,
            template='plotly_white',
            showlegend=False
        )
        return fallback_fig

def create_enhanced_chart(df: pd.DataFrame, 
                         forecast_df: Optional[pd.DataFrame] = None,
                         show_volume: bool = True,
                         show_rsi: bool = True,
                         show_macd: bool = True,
                         symbol: str = "",
                         interval: str = "") -> go.Figure:
    """
    Create multi-panel interactive chart with technical indicators following Plotly best practices.
    
    Features:
    - Professional candlestick chart with forecast overlay
    - Volume bars with color coding
    - RSI indicator with overbought/oversold lines
    - MACD with signal line and histogram
    - SuperTrend AI integration with trend coloring
    - Enhanced hover templates and range selectors
    - Comprehensive error handling and fallbacks
    
    Args:
        df: DataFrame with OHLCV data and technical indicators
        forecast_df: Optional forecast data for overlay
        show_volume: Whether to show volume subplot
        show_rsi: Whether to show RSI subplot
        show_macd: Whether to show MACD subplot
        symbol: Stock symbol for title and context
        interval: Time interval for title
    
    Returns:
        Plotly figure with enhanced multi-panel chart
    """
    
    try:
        # Validate input data
        required_cols = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            raise ValueError(f"Missing required columns: {missing_cols}")
        
        # Ensure timestamp is datetime
        if not pd.api.types.is_datetime64_any_dtype(df['timestamp']):
            df['timestamp'] = pd.to_datetime(df['timestamp'])
        
        # Sort by timestamp
        df = df.sort_values('timestamp').reset_index(drop=True)
        
        # Determine number of rows and subplot configuration
        num_rows = 1
        row_heights = [0.5]
        subplot_titles = [f'{symbol} Price Chart' if symbol else 'Price Chart']
        
        if show_volume and 'volume' in df.columns:
            num_rows += 1
            row_heights.append(0.15)
            subplot_titles.append('Volume')
        
        if show_rsi and 'rsi' in df.columns:
            num_rows += 1
            row_heights.append(0.15)
            subplot_titles.append('RSI')
        
        if show_macd and 'macd' in df.columns:
            num_rows += 1
            row_heights.append(0.2)
            subplot_titles.append('MACD')
        
        # Normalize row heights
        total_height = sum(row_heights)
        row_heights = [h / total_height for h in row_heights]
        
        # Create figure with subplots
        if num_rows == 1:
            fig = go.Figure()
        else:
            fig = make_subplots(
                rows=num_rows, cols=1,
                shared_xaxes=True,
                vertical_spacing=0.03,
                subplot_titles=subplot_titles,
                row_heights=row_heights
            )
    
        current_row = 1
        
        # Enhanced candlestick chart with professional styling
        candlestick = go.Candlestick(
            x=df['timestamp'],
            open=df['open'],
            high=df['high'],
            low=df['low'],
            close=df['close'],
            name='OHLC',
            increasing_line_color='#10b981',
            decreasing_line_color='#ef5350',
            hovertext=[f"Date: {ts}<br>O: ${o:.2f}<br>H: ${h:.2f}<br>L: ${l:.2f}<br>C: ${c:.2f}" 
                       for ts, o, h, l, c in zip(df['timestamp'], df['open'], df['high'], df['low'], df['close'])]
        )
    
        # Add candlestick to figure
        if num_rows == 1:
            fig.add_trace(candlestick)
        else:
            fig.add_trace(candlestick, row=current_row, col=1)
        
        # Add SMAs if available with error handling
        try:
            if 'sma_20' in df.columns and not df['sma_20'].isna().all():
                sma_20 = go.Scatter(
                    x=df['timestamp'], 
                    y=df['sma_20'],
                    name='SMA 20', 
                    line=dict(color='#2196f3', width=1.5),
                    hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>SMA 20: $%{y:.2f}<extra></extra>'
                )
                if num_rows == 1:
                    fig.add_trace(sma_20)
                else:
                    fig.add_trace(sma_20, row=current_row, col=1)
        except Exception as e:
            print(f"Warning: Could not add SMA 20: {e}")
        
        try:
            if 'sma_50' in df.columns and not df['sma_50'].isna().all():
                sma_50 = go.Scatter(
                    x=df['timestamp'], 
                    y=df['sma_50'],
                    name='SMA 50', 
                    line=dict(color='#ff9800', width=1.5),
                    hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>SMA 50: $%{y:.2f}<extra></extra>'
                )
                if num_rows == 1:
                    fig.add_trace(sma_50)
                else:
                    fig.add_trace(sma_50, row=current_row, col=1)
        except Exception as e:
            print(f"Warning: Could not add SMA 50: {e}")
    
        # Add SuperTrend AI if available with dynamic coloring and error handling
        try:
            if 'supertrend' in df.columns and 'super_trend' in df.columns and not df['supertrend'].isna().all():
                # Create segments for dynamic coloring based on trend
                # Group consecutive points with same trend for better visualization
                trend_changes = df['super_trend'].diff().fillna(0) != 0
                segment_starts = df.index[trend_changes].tolist() + [len(df)]
                
                for i in range(len(segment_starts) - 1):
                    start_idx = segment_starts[i]
                    end_idx = segment_starts[i + 1]
                    segment_df = df.iloc[start_idx:end_idx]
                    
                    # Determine color based on trend
                    trend_value = segment_df['super_trend'].iloc[0]
                    color = '#10b981' if trend_value == 1 else '#ef4444'
                    
                    # Create segment
                    supertrend_segment = go.Scatter(
                        x=segment_df['timestamp'],
                        y=segment_df['supertrend'],
                        name='SuperTrend AI' if i == 0 else None,  # Only show legend for first segment
                        line=dict(color=color, width=2),
                        mode='lines',
                        hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>SuperTrend: $%{y:.2f}<br>Trend: %{customdata}<extra></extra>',
                        customdata=[('Bullish' if trend_value == 1 else 'Bearish')] * len(segment_df),
                        showlegend=False if i > 0 else True
                    )
                    
                    # Add segment to figure
                    if num_rows == 1:
                        fig.add_trace(supertrend_segment)
                    else:
                        fig.add_trace(supertrend_segment, row=current_row, col=1)
        except Exception as e:
            print(f"Warning: Could not add SuperTrend AI: {e}")
        
        # Add upper/lower bands with dynamic fill based on trend
        try:
            if 'super_upper' in df.columns and 'super_lower' in df.columns:
                # Create trend-based fill areas
                trend_changes = df['super_trend'].diff().fillna(0) != 0
                segment_starts = df.index[trend_changes].tolist() + [len(df)]
                
                for i in range(len(segment_starts) - 1):
                    start_idx = segment_starts[i]
                    end_idx = segment_starts[i + 1]
                    segment_df = df.iloc[start_idx:end_idx]
                    
                    # Determine fill color based on trend
                    trend_value = segment_df['super_trend'].iloc[0]
                    fill_color = 'rgba(16, 185, 129, 0.1)' if trend_value == 1 else 'rgba(239, 68, 68, 0.1)'
                    line_color = 'rgba(16, 185, 129, 0.6)' if trend_value == 1 else 'rgba(239, 68, 68, 0.6)'
                    
                    # Upper band segment
                    upper_band = go.Scatter(
                        x=segment_df['timestamp'],
                        y=segment_df['super_upper'],
                        name='ST Upper' if i == 0 else None,
                        line=dict(color=line_color, width=1, dash='dot'),
                        mode='lines',
                        showlegend=False,
                        hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>ST Upper: $%{y:.2f}<extra></extra>'
                    )
                
                    # Lower band segment with fill
                    lower_band = go.Scatter(
                        x=segment_df['timestamp'],
                        y=segment_df['super_lower'],
                        name='ST Lower' if i == 0 else None,
                        line=dict(color=line_color, width=1, dash='dot'),
                        fill='tonexty',
                        fillcolor=fill_color,
                        mode='lines',
                        showlegend=False,
                        hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>ST Lower: $%{y:.2f}<extra></extra>'
                    )
                    
                    if num_rows == 1:
                        fig.add_trace(upper_band)
                        fig.add_trace(lower_band)
                    else:
                        fig.add_trace(upper_band, row=current_row, col=1)
                        fig.add_trace(lower_band, row=current_row, col=1)
        except Exception as e:
            print(f"Warning: Could not add SuperTrend bands: {e}")
        
        # Add adaptive MA if available
        try:
            if 'perf_ama' in df.columns and not df['perf_ama'].isna().all():
                perf_ama = go.Scatter(
                    x=df['timestamp'],
                    y=df['perf_ama'],
                    name='Adaptive MA',
                    line=dict(color='purple', width=1.5, dash='dash'),
                    mode='lines',
                    hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>Adaptive MA: $%{y:.2f}<extra></extra>'
                )
                
                if num_rows == 1:
                    fig.add_trace(perf_ama)
                else:
                    fig.add_trace(perf_ama, row=current_row, col=1)
        except Exception as e:
            print(f"Warning: Could not add Adaptive MA: {e}")
        
        # Add signal flags with performance metrics
        try:
            if 'supertrend_signal' in df.columns:
                signals = df[df['supertrend_signal'] != 0]
                if len(signals) > 0:
                    # Buy signals (green flags)
                    buy_signals = signals[signals['supertrend_signal'] == 1]
                    if len(buy_signals) > 0:
                        buy_flags = go.Scatter(
                            x=buy_signals['timestamp'],
                            y=buy_signals['high'] * 1.01,  # Position above high
                            mode='markers+text',
                            marker=dict(
                                symbol='triangle-up',
                                size=12,
                                color='green',
                                line=dict(width=2, color='darkgreen')
                            ),
                            text=[f"B{i+1}" for i in range(len(buy_signals))],
                            textposition='top center',
                            name='Buy Signals',
                            hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>Buy Signal %{text}<br>Price: $%{y:.2f}<br>ST Level: $%{customdata:.2f}<extra></extra>',
                            customdata=buy_signals['supertrend']
                        )
                        
                        if num_rows == 1:
                            fig.add_trace(buy_flags)
                        else:
                            fig.add_trace(buy_flags, row=current_row, col=1)
                    
                    # Sell signals (red flags)
                    sell_signals = signals[signals['supertrend_signal'] == -1]
                    if len(sell_signals) > 0:
                        sell_flags = go.Scatter(
                            x=sell_signals['timestamp'],
                            y=sell_signals['low'] * 0.99,  # Position below low
                            mode='markers+text',
                            marker=dict(
                                symbol='triangle-down',
                                size=12,
                                color='red',
                                line=dict(width=2, color='darkred')
                            ),
                            text=[f"S{i+1}" for i in range(len(sell_signals))],
                            textposition='bottom center',
                            name='Sell Signals',
                            hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>Sell Signal %{text}<br>Price: $%{y:.2f}<br>ST Level: $%{customdata:.2f}<extra></extra>',
                            customdata=sell_signals['supertrend']
                        )
                        
                        if num_rows == 1:
                            fig.add_trace(sell_flags)
                        else:
                            fig.add_trace(sell_flags, row=current_row, col=1)
        except Exception as e:
            print(f"Warning: Could not add signal flags: {e}")
        
        # Add forecast if available
        try:
            if forecast_df is not None and not forecast_df.empty:
                # Add confidence interval
                upper_band = go.Scatter(
                    x=forecast_df['timestamp'],
                    y=forecast_df.get('upper_95', forecast_df.get('upper', [])),
                    name='Upper 95% CI',
                    line=dict(width=0),
                    showlegend=False,
                    hoverinfo='skip'
                )
                
                lower_band = go.Scatter(
                    x=forecast_df['timestamp'],
                    y=forecast_df.get('lower_95', forecast_df.get('lower', [])),
                    name='Confidence Interval',
                    line=dict(width=0),
                    fillcolor='rgba(255, 152, 0, 0.2)',
                    fill='tonexty',
                    showlegend=True,
                    hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>CI: $%{y:.2f}<extra></extra>'
                )
                
                forecast_line = go.Scatter(
                    x=forecast_df['timestamp'],
                    y=forecast_df.get('price_forecast', forecast_df.get('mean', [])),
                    name='Forecast',
                    line=dict(color='#ff9800', width=3, dash='dash'),
                    mode='lines+markers',
                    marker=dict(size=6),
                    hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>Forecast: $%{y:.2f}<extra></extra>'
                )
                
                if num_rows == 1:
                    fig.add_trace(upper_band)
                    fig.add_trace(lower_band)
                    fig.add_trace(forecast_line)
                else:
                    fig.add_trace(upper_band, row=current_row, col=1)
                    fig.add_trace(lower_band, row=current_row, col=1)
                    fig.add_trace(forecast_line, row=current_row, col=1)
        except Exception as e:
            print(f"Warning: Could not add forecast: {e}")
        
        # Volume bars with color coding
        try:
            if show_volume and 'volume' in df.columns:
                current_row += 1
                colors = ['#10b981' if close >= open_ else '#ef5350' 
                          for close, open_ in zip(df['close'], df['open'])]
                
                volume_bar = go.Bar(
                    x=df['timestamp'],
                    y=df['volume'],
                    name='Volume',
                    marker_color=colors,
                    showlegend=False,
                    hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>Volume: %{y:,.0f}<extra></extra>'
                )
                fig.add_trace(volume_bar, row=current_row, col=1)
        except Exception as e:
            print(f"Warning: Could not add volume: {e}")
    
        # RSI indicator
        try:
            if show_rsi and 'rsi' in df.columns and not df['rsi'].isna().all():
                current_row += 1
                rsi_line = go.Scatter(
                    x=df['timestamp'],
                    y=df['rsi'],
                    name='RSI',
                    line=dict(color='#9c27b0', width=2),
                    hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>RSI: %{y:.2f}<extra></extra>'
                )
                fig.add_trace(rsi_line, row=current_row, col=1)
                
                # Overbought/oversold lines
                fig.add_hline(y=70, line_dash="dash", line_color="red", 
                              annotation_text="Overbought (70)", row=current_row, col=1)
                fig.add_hline(y=30, line_dash="dash", line_color="green", 
                              annotation_text="Oversold (30)", row=current_row, col=1)
        except Exception as e:
            print(f"Warning: Could not add RSI: {e}")
    
        # MACD
        try:
            if show_macd and 'macd' in df.columns and not df['macd'].isna().all():
                current_row += 1
                macd_line = go.Scatter(
                    x=df['timestamp'], y=df['macd'],
                    name='MACD', line=dict(color='#2196f3', width=2),
                    hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>MACD: %{y:.4f}<extra></extra>'
                )
                signal_line = go.Scatter(
                    x=df['timestamp'], y=df['macd_signal'],
                    name='Signal', line=dict(color='#ff5722', width=2),
                    hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>Signal: %{y:.4f}<extra></extra>'
                )
                hist_bar = go.Bar(
                    x=df['timestamp'], y=df['macd_hist'],
                    name='Histogram', marker_color='gray',
                    hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>Hist: %{y:.4f}<extra></extra>'
                )
                
                fig.add_trace(macd_line, row=current_row, col=1)
                fig.add_trace(signal_line, row=current_row, col=1)
                fig.add_trace(hist_bar, row=current_row, col=1)
        except Exception as e:
            print(f"Warning: Could not add MACD: {e}")
        
        # Enhanced layout with professional styling
        height = 400 + (num_rows - 1) * 200
        title_text = f'{symbol} - {interval} Technical Analysis' if symbol and interval else 'Technical Analysis Chart'
        
        fig.update_layout(
            title=title_text,
            height=height,
            hovermode='x unified',
            xaxis_rangeslider_visible=False,
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
                bgcolor="rgba(0,0,0,0)",  # Transparent
                bordercolor="rgba(0,0,0,0)"  # No border
            ),
            margin=dict(l=50, r=50, t=80, b=50),
            template='plotly_white'
        )
        
        # Add range selector buttons
        try:
            if num_rows == 1:
                # Simple figure - no row/col parameters needed
                fig.update_xaxes(
                    rangeselector=dict(
                        buttons=list([
                            dict(count=1, label="1D", step="day", stepmode="backward"),
                            dict(count=7, label="1W", step="day", stepmode="backward"),
                            dict(count=1, label="1M", step="month", stepmode="backward"),
                            dict(count=3, label="3M", step="month", stepmode="backward"),
                            dict(count=6, label="6M", step="month", stepmode="backward"),
                            dict(count=1, label="1Y", step="year", stepmode="backward"),
                            dict(step="all", label="All")
                        ])
                    )
                )
            else:
                # Subplot figure - use row/col parameters
                fig.update_xaxes(
                    rangeselector=dict(
                        buttons=list([
                            dict(count=1, label="1D", step="day", stepmode="backward"),
                            dict(count=7, label="1W", step="day", stepmode="backward"),
                            dict(count=1, label="1M", step="month", stepmode="backward"),
                            dict(count=3, label="3M", step="month", stepmode="backward"),
                            dict(count=6, label="6M", step="month", stepmode="backward"),
                            dict(count=1, label="1Y", step="year", stepmode="backward"),
                            dict(step="all", label="All")
                        ])
                    ),
                    row=1, col=1
                )
        except Exception as e:
            print(f"Warning: Could not add range selector: {e}")
        
        return fig
        
    except Exception as e:
        print(f"Error creating enhanced chart: {e}")
        # Return a simple fallback chart
        fallback_fig = go.Figure()
        fallback_fig.add_trace(go.Scatter(
            x=df['timestamp'] if 'timestamp' in df.columns else range(len(df)),
            y=df['close'] if 'close' in df.columns else [0] * len(df),
            mode='lines',
            name='Price',
            line=dict(color='#2196f3', width=2)
        ))
        fallback_fig.update_layout(
            title=f'{symbol} - {interval} (Fallback Chart)' if symbol and interval else 'Fallback Chart',
            height=400,
            template='plotly_white'
        )
        return fallback_fig


# ============================================================================
# FEATURE IMPORTANCE & PERFORMANCE METRICS
# ============================================================================

def plot_feature_importance(model, feature_names: list, top_n: int = 15) -> go.Figure:
    """
    Enhanced feature importance chart with Plotly.
    
    Args:
        model: Trained XGBoost model with feature_importances_ attribute
        feature_names: List of feature names
        top_n: Number of top features to display
    
    Returns:
        Plotly figure object
    """
    
    # Get feature importance
    importance_df = pd.DataFrame({
        'feature': feature_names,
        'importance': model.feature_importances_
    }).sort_values('importance', ascending=False).head(top_n)
    
    fig = go.Figure()
    
    fig.add_trace(
        go.Bar(
            y=importance_df['feature'],
            x=importance_df['importance'],
            orientation='h',
            marker=dict(
                color=importance_df['importance'],
                colorscale='Viridis',
                showscale=True,
                colorbar=dict(title="Importance")
            ),
            text=[f"{val:.4f}" for val in importance_df['importance']],
            textposition='auto',
            hovertemplate='<b>%{y}</b><br>Importance: %{x:.4f}<extra></extra>'
        )
    )
    
    fig.update_layout(
        title=f"Top {top_n} Feature Importance - XGBoost Model",
        xaxis_title="Importance Score",
        yaxis_title="Feature",
        height=400 + (top_n * 20),
        margin=dict(l=200, r=20, t=60, b=40),
        hovermode='closest'
    )
    
    return fig


def render_performance_metrics(data: pd.DataFrame) -> None:
    """
    Display comprehensive performance metrics dashboard.
    
    Calculates and visualizes:
    - Sharpe Ratio (risk-adjusted returns)
    - Maximum Drawdown
    - Annualized Volatility
    - Win Rate
    - Cumulative Returns Chart
    - Drawdown Analysis Chart
    """
    
    st.subheader("📊 Performance Metrics")
    
    # Calculate metrics
    returns = data['close'].pct_change().dropna()
    
    if len(returns) == 0:
        st.warning("⚠️ Insufficient data for performance metrics")
        return
    
    cumulative_returns = (1 + returns).cumprod() - 1
    
    # Sharpe Ratio (assuming 2% risk-free rate)
    risk_free_rate = 0.02
    trading_days = 252
    excess_returns = returns - (risk_free_rate / trading_days)
    sharpe_ratio = np.sqrt(trading_days) * excess_returns.mean() / returns.std() if returns.std() > 0 else 0
    
    # Maximum Drawdown
    cumulative = (1 + returns).cumprod()
    running_max = cumulative.expanding().max()
    drawdown = (cumulative - running_max) / running_max
    max_drawdown = drawdown.min()
    
    # Volatility (annualized)
    volatility = returns.std() * np.sqrt(trading_days)
    
    # Win Rate
    positive_days = (returns > 0).sum()
    total_days = len(returns)
    win_rate = positive_days / total_days if total_days > 0 else 0
    
    # Average gain/loss
    avg_gain = returns[returns > 0].mean() if (returns > 0).any() else 0
    avg_loss = returns[returns < 0].mean() if (returns < 0).any() else 0
    
    # Display metrics in columns
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric(
            "Sharpe Ratio",
            f"{sharpe_ratio:.2f}",
            help="Risk-adjusted return (>1 is good, >2 is excellent)"
        )
    
    with col2:
        st.metric(
            "Max Drawdown",
            f"{max_drawdown:.2%}",
            delta=f"{max_drawdown:.2%}",
            delta_color="inverse",
            help="Largest peak-to-trough decline"
        )
    
    with col3:
        st.metric(
            "Volatility (Ann.)",
            f"{volatility:.2%}",
            help="Annualized standard deviation of returns"
        )
    
    with col4:
        st.metric(
            "Win Rate",
            f"{win_rate:.1%}",
            help="Percentage of positive return days"
        )
    
    with col5:
        profit_factor = abs(avg_gain / avg_loss) if avg_loss != 0 else 0
        st.metric(
            "Profit Factor",
            f"{profit_factor:.2f}",
            help="Avg gain / Avg loss ratio"
        )
    
    # Cumulative returns chart
    fig_returns = go.Figure()
    
    fig_returns.add_trace(
        go.Scatter(
            x=data['timestamp'][1:],  # Skip first row (NaN return)
            y=cumulative_returns * 100,
            name='Cumulative Returns',
            fill='tozeroy',
            fillcolor='rgba(76, 175, 80, 0.2)',
            line=dict(color='#4caf50', width=2),
            hovertemplate='Date: %{x}<br>Return: %{y:.2f}%<extra></extra>'
        )
    )
    
    fig_returns.update_layout(
        title="Cumulative Returns Over Time",
        xaxis_title="Date",
        yaxis_title="Return %",
        height=400,
        hovermode='x unified',
        margin=dict(l=50, r=50, t=60, b=50)
    )
    
    st.plotly_chart(fig_returns, use_container_width=True, key="returns_chart")
    
    # Drawdown chart
    fig_dd = go.Figure()
    
    fig_dd.add_trace(
        go.Scatter(
            x=data['timestamp'][1:],
            y=drawdown * 100,
            name='Drawdown',
            fill='tozeroy',
            fillcolor='rgba(244, 67, 54, 0.3)',
            line=dict(color='#f44336', width=2),
            hovertemplate='Date: %{x}<br>Drawdown: %{y:.2f}%<extra></extra>'
        )
    )
    
    fig_dd.update_layout(
        title="Drawdown Analysis",
        xaxis_title="Date",
        yaxis_title="Drawdown %",
        height=300,
        hovermode='x unified',
        margin=dict(l=50, r=50, t=60, b=50)
    )
    
    st.plotly_chart(fig_dd, use_container_width=True, key="drawdown_chart")
    
    # Distribution of returns
    col_left, col_right = st.columns(2)
    
    with col_left:
        fig_hist = go.Figure()
        fig_hist.add_trace(
            go.Histogram(
                x=returns * 100,
                nbinsx=50,
                name='Return Distribution',
                marker_color='#2196f3',
                hovertemplate='Return: %{x:.2f}%<br>Count: %{y}<extra></extra>'
            )
        )
        fig_hist.update_layout(
            title="Return Distribution",
            xaxis_title="Daily Return %",
            yaxis_title="Frequency",
            height=300,
            showlegend=False
        )
        st.plotly_chart(fig_hist, use_container_width=True, key="returns_histogram")
    
    with col_right:
        # Return statistics table
        stats_df = pd.DataFrame({
            'Metric': [
                'Total Return',
                'Annualized Return',
                'Best Day',
                'Worst Day',
                'Avg Daily Return',
                'Std Daily Return'
            ],
            'Value': [
                f"{cumulative_returns.iloc[-1]:.2%}",
                f"{(cumulative_returns.iloc[-1] / (len(returns) / trading_days)):.2%}",
                f"{returns.max():.2%}",
                f"{returns.min():.2%}",
                f"{returns.mean():.4%}",
                f"{returns.std():.4%}"
            ]
        })
        
        st.dataframe(stats_df, use_container_width=True, hide_index=True)


def plot_garch_forecast_with_price_bands(forecast_df: pd.DataFrame, current_price: float, symbol: str = "", interval: str = "") -> go.Figure:
    """
    Create GARCH forecast chart with price bands and error handling.
    
    Args:
        forecast_df: Forecast data with price bands
        current_price: Current stock price
        symbol: Stock symbol for title
        interval: Time interval for title
    
    Returns:
        Plotly figure with GARCH forecast chart
    """
    try:
        df = forecast_df.copy()
        if df.empty:
            raise ValueError("Forecast DataFrame is empty")
        
        # Ensure timestamp is datetime
        if not pd.api.types.is_datetime64_any_dtype(df['timestamp']):
            df['timestamp'] = pd.to_datetime(df['timestamp'])
        
        df = df.sort_values("timestamp").reset_index(drop=True)

        df["price_forecast"] = np.nan
        for idx in range(len(df)):
            if idx == 0:
                df.loc[idx, "price_forecast"] = current_price * (1.0 + df.loc[idx, "mean"])
            else:
                df.loc[idx, "price_forecast"] = df.loc[idx - 1, "price_forecast"] * (1.0 + df.loc[idx, "mean"])

        z_score = 1.96
        df["upper_95"] = df["price_forecast"] + (current_price * df["volatility"] * z_score)
        df["lower_95"] = df["price_forecast"] - (current_price * df["volatility"] * z_score)

        fig = go.Figure()
        
        # Upper confidence band
        fig.add_trace(
            go.Scatter(
                x=df["timestamp"],
                y=df["upper_95"],
                name="Upper 95%",
                line=dict(color="rgba(239,68,68,0.4)", dash="dot"),
                mode="lines",
                hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>Upper 95%: $%{y:.2f}<extra></extra>'
            )
        )
        
        # Lower confidence band with fill
        fig.add_trace(
            go.Scatter(
                x=df["timestamp"],
                y=df["lower_95"],
                name="Lower 95%",
                line=dict(color="rgba(16,185,129,0.4)", dash="dot"),
                fill="tonexty",
                fillcolor="rgba(148,163,184,0.15)",
                mode="lines",
                hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>Lower 95%: $%{y:.2f}<extra></extra>'
            )
        )
        
        # Expected price forecast
        fig.add_trace(
            go.Scatter(
                x=df["timestamp"],
                y=df["price_forecast"],
                name="Expected Price",
                line=dict(color="#f97316", width=3),
                mode="lines+markers",
                hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>Expected Price: $%{y:.2f}<extra></extra>'
            )
        )
        
        title_text = f'{symbol} - {interval} GARCH Price Forecast with Confidence Bands' if symbol and interval else 'GARCH Price Forecast with Confidence Bands'
        fig.update_layout(
            title=title_text,
            xaxis_title="Date",
            yaxis_title="Price ($)",
            hovermode="x unified",
            height=520,
            template='plotly_white'
        )
        
        # Add range selector
        fig.update_xaxes(
            rangeselector=dict(
                buttons=list([
                    dict(count=1, label="1D", step="day", stepmode="backward"),
                    dict(count=7, label="1W", step="day", stepmode="backward"),
                    dict(count=1, label="1M", step="month", stepmode="backward"),
                    dict(step="all", label="All")
                ])
            )
        )
        
        return fig
        
    except Exception as e:
        print(f"Error creating GARCH forecast chart: {e}")
        # Return fallback chart
        fallback_fig = go.Figure()
        fallback_fig.add_trace(go.Scatter(
            x=[0, 1, 2, 3, 4],
            y=[0, 1, 2, 1, 0],
            mode='lines',
            name='GARCH Forecast Error',
            line=dict(color='#ef5350', width=2)
        ))
        fallback_fig.update_layout(
            title=f'{symbol} - {interval} GARCH Forecast Error' if symbol and interval else 'GARCH Forecast Error',
            height=520,
            template='plotly_white'
        )
        return fallback_fig


def _prepare_forecast_for_chart(forecast_df: pd.DataFrame, current_price: float) -> pd.DataFrame:
    """
    Transform ARIMA-GARCH forecast (log returns) into actual price forecasts for chart display.
    
    Args:
        forecast_df: DataFrame with columns ['timestamp', 'mean', 'volatility']
                    where 'mean' contains log returns
        current_price: Current stock price to use as starting point
    
    Returns:
        DataFrame with added columns ['price_forecast', 'upper_95', 'lower_95']
    """
    if forecast_df is None or forecast_df.empty:
        return forecast_df
    
    df = forecast_df.copy()
    
    # Ensure timestamp is datetime
    if not pd.api.types.is_datetime64_any_dtype(df['timestamp']):
        df['timestamp'] = pd.to_datetime(df['timestamp'])
    
    df = df.sort_values("timestamp").reset_index(drop=True)
    
    # Convert log returns to cumulative price forecast
    df["price_forecast"] = np.nan
    for idx in range(len(df)):
        if idx == 0:
            # First forecast: apply return to current price
            df.loc[idx, "price_forecast"] = current_price * (1.0 + df.loc[idx, "mean"])
        else:
            # Subsequent forecasts: compound from previous forecast
            df.loc[idx, "price_forecast"] = df.loc[idx - 1, "price_forecast"] * (1.0 + df.loc[idx, "mean"])
    
    # Calculate 95% confidence intervals
    z_score = 1.96  # 95% confidence
    df["upper_95"] = df["price_forecast"] + (current_price * df["volatility"] * z_score)
    df["lower_95"] = df["price_forecast"] - (current_price * df["volatility"] * z_score)
    
    return df


def _prepare_uploaded_frame(upload) -> pd.DataFrame:
    frame = pd.read_csv(upload)
    if frame.empty:
        raise ValueError("Uploaded CSV is empty")

    if "timestamp" not in frame.columns:
        time_column = next((col for col in ("time", "Time") if col in frame.columns), None)
        if time_column is None:
            raise ValueError("CSV must include a 'timestamp' column or epoch time column")
        frame["timestamp"] = pd.to_datetime(frame[time_column], unit="s")

    frame = frame.drop(columns=[col for col in ("time", "Time") if col in frame.columns], errors="ignore")
    frame = frame.rename(
        columns={
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
        }
    )

    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        raise ValueError(f"CSV missing required columns: {sorted(missing)}")

    if "volume" not in frame.columns:
        frame["volume"] = np.nan

    numeric_columns = [col for col in ["open", "high", "low", "close", "volume"] if col in frame.columns]
    frame[numeric_columns] = frame[numeric_columns].apply(pd.to_numeric, errors="coerce")

    frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce", utc=True).dt.tz_convert(None)
    frame = frame.dropna(subset=["timestamp", "close"])
    frame = frame.sort_values("timestamp").drop_duplicates("timestamp")
    frame["target"] = frame["close"].shift(-1).ffill()
    return frame


def _detect_interval(frame: pd.DataFrame) -> str:
    timestamps = pd.to_datetime(frame["timestamp"], errors="coerce")
    diffs = timestamps.sort_values().diff().dropna()
    if diffs.empty:
        return "1d"
    median_diff = diffs.median()
    if median_diff >= pd.Timedelta(days=1):
        return "1d"
    if median_diff >= pd.Timedelta(hours=1):
        hours = int(round(median_diff.total_seconds() / 3600))
        return f"{hours * 60}min"
    minutes = max(1, int(round(median_diff.total_seconds() / 60)))
    return f"{minutes}min"


def ensure_daily_for_garch(
    frame: pd.DataFrame,
    *,
    forecast_enabled: bool,
    symbol: str | None = None,
) -> tuple[pd.DataFrame, str]:
    if frame.empty:
        st.error("Uploaded dataset is empty after preprocessing.")
        return frame, "1d"

    detected_interval = _detect_interval(frame)
    timestamps = pd.to_datetime(frame["timestamp"], errors="coerce")
    start_date = timestamps.min()
    end_date = timestamps.max()
    st.info(
        "\n".join(
            [
                f"Detected frequency: {detected_interval}",
                f"Date range: {start_date.date()} to {end_date.date()}",
                f"Rows available: {len(frame):,}",
            ]
        )
    )

    if not forecast_enabled:
        st.info("Forecasting disabled; keeping original cadence for modeling.")
        return frame, detected_interval

    if detected_interval in {"1d", "daily"}:
        st.success("Data already daily; ARIMA-GARCH diagnostics can run without resampling.")
        return frame, "1d"

    st.warning(
        "Intraday data detected; resampling to daily bars to satisfy ARIMA-GARCH diagnostic requirements."
    )
    indexed = frame.copy()
    indexed["timestamp"] = timestamps
    indexed = indexed.dropna(subset=["timestamp"]).sort_values("timestamp")
    indexed = indexed.set_index("timestamp")

    aggregations = {
        "open": "first",
        "high": "max",
        "low": "min",
        "close": "last",
    }
    if "volume" in indexed:
        aggregations["volume"] = "sum"

    before_count = len(indexed)
    daily = indexed.resample("1D", label="right", closed="right").agg(aggregations).dropna(subset=["close"])
    after_count = len(daily)

    if daily.empty or after_count == 0:
        st.error("Resampling produced no rows; falling back to original cadence.")
        return frame, detected_interval

    compression = before_count / after_count if after_count else float("inf")
    st.info(
        f"Resampled rows: {before_count:,} -> {after_count:,} (compression ×{compression:.2f})."
    )
    st.caption("Daily resampling is required for Ljung-Box and ARCH-LM diagnostic stability.")

    daily = daily.reset_index()
    daily["target"] = daily["close"].shift(-1).ffill()
    return daily, "1d"


@dataclass(slots=True)
class MeanBaselineTrainer:
    """Lightweight trainer that predicts the mean of the target column."""

    target_col: str
    weight_col: Optional[str] = None

    def train(self, frame: pd.DataFrame):
        target_mean = float(frame[self.target_col].mean())

        class _Model:
            def __init__(self, fill_value: float):
                self._fill_value = fill_value

            def predict(self, features: pd.DataFrame) -> np.ndarray:
                return np.full(len(features), self._fill_value, dtype=float)

        return _Model(target_mean)


def _datetimes_from_inputs(start: date, end: date) -> tuple[datetime, datetime]:
    start_dt = datetime.combine(start, time.min)
    end_dt = datetime.combine(end, time.max)
    if start_dt >= end_dt:
        raise ValueError("Start date must be earlier than end date")
    return start_dt, end_dt


def _generate_synthetic(periods: int = 2500, freq: str = "30min") -> pd.DataFrame:
    end = datetime.now().replace(minute=0, second=0, microsecond=0)
    step = pd.to_timedelta(freq)
    index = pd.date_range(end - step * (periods - 1), periods=periods, freq=freq)
    base = np.linspace(100.0, 120.0, periods)
    noise = np.random.default_rng(42).normal(scale=0.6, size=periods)
    close = base + noise
    frame = pd.DataFrame(
        {
            "timestamp": index,
            "open": close + np.random.default_rng(1).normal(scale=0.2, size=periods),
            "high": close + np.abs(np.random.default_rng(2).normal(scale=0.4, size=periods)),
            "low": close - np.abs(np.random.default_rng(3).normal(scale=0.4, size=periods)),
            "close": close,
            "volume": np.linspace(1_000, 3_000, periods) + np.random.default_rng(4).normal(scale=40, size=periods),
        }
    )
    frame["target"] = frame["close"].shift(-1).ffill()
    return frame


def _build_trainer(mode: str, target_col: str) -> object:
    if mode == "XGBoost":
        params = {
            "n_estimators": 150,
            "max_depth": 3,
            "learning_rate": 0.1,
            "subsample": 0.7,
            "colsample_bytree": 0.8,
            "n_jobs": 1,
            "verbosity": 0,
        }
        return ModelTrainer(params=params, target_col=target_col)
    return MeanBaselineTrainer(target_col=target_col)


def _build_pipeline(
    provider_mode: str,
    interval: str,
    trainer_mode: str,
    forecast_enabled: bool,
    forecast_horizon: int,
    forecast_strategy: str,
    api_key: Optional[str],
    polygon_key: Optional[str],
    uploaded_frame: Optional[pd.DataFrame],
) -> tuple[OptionPipeline, HistoricalDataFetcher]:
    config = AppConfig()
    config.ensure_directories()

    cache_dir = config.feature_cache_dir / "streamlit_fetch"
    cache = FileCacheBackend(cache_dir=cache_dir)

    min_forecast_points = max(200, forecast_horizon * 5)

    if provider_mode == "Synthetic sample":
        frame = _generate_synthetic()
        provider = StaticDataProvider(frame=frame)
        min_rows = 200
        min_span_days = 30
        min_forecast_points = max(min_forecast_points, 200)
    elif provider_mode == "Uploaded CSV":
        if uploaded_frame is None:
            raise ValueError("No CSV provided for upload mode")
        frame = uploaded_frame
        provider = StaticDataProvider(frame=frame)
        min_rows = 50
        min_span_days = 60
        min_forecast_points = min(len(frame), max(50, forecast_horizon * 5))
    elif provider_mode == "Polygon API":
        # Single Polygon provider (PRIMARY)
        provider = PolygonProvider(api_key=polygon_key)
        if interval == "1d":
            min_rows, min_span_days = 252, 365
        elif interval == "4h":
            min_rows, min_span_days = 50, 30  # 4h bars: ~1-2 per day, 50 bars = ~25-50 days
        else:
            min_rows, min_span_days = 500, 30
        min_forecast_points = max(min_forecast_points, 200)
    elif provider_mode == "Alpha Vantage API":
        # Single Alpha Vantage provider (SECONDARY)
        provider = AlphaVantageProvider(api_key=api_key)
        if interval == "1d":
            min_rows, min_span_days = 252, 365
        elif interval == "4h":
            min_rows, min_span_days = 50, 30
        else:
            min_rows, min_span_days = 500, 30
        min_forecast_points = max(min_forecast_points, 200)
    elif provider_mode == "Yahoo Finance":
        # Yahoo Finance provider (FREE - NO API KEY!)
        from src.option_analysis.data_providers import YahooFinanceProvider
        provider = YahooFinanceProvider()
        if interval == "1d":
            min_rows, min_span_days = 252, 365
        elif interval == "4h":
            min_rows, min_span_days = 50, 30
        else:
            min_rows, min_span_days = 500, 30
        min_forecast_points = max(min_forecast_points, 200)
    elif provider_mode == "Auto":
        # Multi-provider with automatic fallback (NEW ORDER)
        # Polygon → Alpha Vantage → Yahoo Finance
        provider = DataProviderManager(
            polygon_key=polygon_key,
            alpha_vantage_key=api_key
        )
        if interval == "1d":
            min_rows, min_span_days = 252, 365
        elif interval == "4h":
            min_rows, min_span_days = 50, 30
        else:
            min_rows, min_span_days = 500, 30
        min_forecast_points = max(min_forecast_points, 200)
    else:
        # Legacy fallback (should not reach here with new UI)
        provider = AlphaVantageProvider(api_key=api_key)
        if interval == "1d":
            min_rows, min_span_days = 252, 365
        elif interval == "4h":
            min_rows, min_span_days = 50, 30
        else:
            min_rows, min_span_days = 500, 30
        min_forecast_points = max(min_forecast_points, 200)

    fetcher = HistoricalDataFetcher(
        provider=provider,
        cache=cache,
        min_rows=min_rows,
        min_span_days=min_span_days,
    )

    trainer = _build_trainer(trainer_mode, target_col="target")
    forecaster = None
    if forecast_enabled:
        if forecast_strategy == "Automated optimizer":
            initial_window = 300 if "min" in interval else 200
            forecaster = ARIMAGARCHOptimizer(
                significance=0.05,
                lb_lags=10,
                max_total_order=8,
                evaluate_walk_forward=True,
                walk_initial_window=initial_window,
                walk_horizon=1,
                walk_window_type="expanding",
                walk_step_size=1,
                acf_lags=12,
                acf_threshold=0.15,
            )
        else:
            forecaster = ARIMAGARCHForecaster(arima_order=(1, 0, 1), garch_order=(1, 1))

    pipeline = OptionPipeline(
        config=config,
        fetcher=fetcher,
        collector=TimeframeCollector(),
        leakage=DataLeakagePrevention(timestamp_col="timestamp", target_col="target"),
        engineer=FeatureEngineer(steps=[]),
        trainer=trainer,
        forecaster=forecaster,
        forecast_horizon=forecast_horizon,
        minimum_forecast_points=min_forecast_points,
    )

    return pipeline, fetcher


def _load_secret_api_key() -> str:
    """Load API key from Streamlit secrets or environment variable."""
    # Try Streamlit secrets first (new key name)
    if hasattr(st, "secrets"):
        try:
            return st.secrets.get("ALPHAVANTAGE_API_KEY", "")
        except Exception:
            pass
    
    # Try environment variable (new key name from export script)
    api_key = os.getenv("ALPHAVANTAGE_API_KEY", "")
    if api_key:
        return api_key
    
    # Fallback to old key name for backwards compatibility
    if hasattr(st, "secrets"):
        try:
            return st.secrets.get("ALPHA_VANTAGE_API_KEY", "")
        except Exception:
            pass
    
    return os.getenv("ALPHA_VANTAGE_API_KEY", "")


def _fetch_from_alpha_vantage(symbol: str, start_dt: datetime, end_dt: datetime, interval: str, api_key: str) -> pd.DataFrame:
    """Fetch data from Alpha Vantage using the foolproof client."""
    cfg = AlphaConfig(api_key=api_key)
    client = AlphaVantageClient(cfg)
    return client.fetch(symbol=symbol, start=start_dt, end=end_dt, interval=interval)


def _optimization_candidates_frame(report: OptimizationReport, limit: int = 5) -> pd.DataFrame:
    rows = []
    for idx, candidate in enumerate(report.candidates[:limit], start=1):
        rows.append(
            {
                "Rank": idx,
                "ARIMA": candidate.config.arima_order,
                "GARCH": candidate.config.garch_order,
                "Distribution": candidate.config.distribution,
                "AIC": candidate.aic,
                "BIC": candidate.bic,
                "Diagnostics Pass": candidate.diagnostics.passes_all(),
            }
        )
    return pd.DataFrame(rows)


def _render_walk_forward_metrics(metrics: WalkForwardMetrics) -> None:
    grid = st.columns(4)
    grid[0].metric("RMSE", f"{metrics.rmse:.4f}")
    grid[1].metric("MAE", f"{metrics.mae:.4f}")
    grid[2].metric("MAPE", f"{metrics.mape * 100:.2f}%" if np.isfinite(metrics.mape) else "—")
    grid[3].metric("Directional Accuracy", f"{metrics.directional_accuracy * 100:.2f}%" if np.isfinite(metrics.directional_accuracy) else "—")
    st.write(f"R²: {metrics.r_squared:.4f}" if np.isfinite(metrics.r_squared) else "R² not available")
    st.dataframe(metrics.predictions.tail(25), use_container_width=True)


def _render_optimization_report(report: OptimizationReport) -> None:
    best = report.best_result
    st.markdown(
        f"**Best configuration**: ARIMA{best.config.arima_order} + GARCH{best.config.garch_order}"
        f" ({best.config.distribution})"
    )
    st.write(f"AIC: {best.aic:.2f} | BIC: {best.bic:.2f}")

    stationarity = report.stationarity
    st.write(
        "Stationarity checks: "
        f"ADF p={stationarity.adf_pvalue:.4f}, KPSS p={stationarity.kpss_pvalue:.4f}, "
        f"PP p={stationarity.pp_pvalue:.4f}, differencing order={stationarity.difference_order}"
    )

    diag = best.diagnostics
    diag_table = pd.DataFrame(
        [
            {"Test": "Ljung-Box", "p-value": diag.ljung_box_pvalue, "Pass": diag.ljung_box_pass},
            {"Test": "ARCH-LM", "p-value": diag.arch_lm_pvalue, "Pass": diag.arch_lm_pass},
            {"Test": "Jarque-Bera", "p-value": diag.jarque_bera_pvalue, "Pass": diag.jarque_bera_pass},
        ]
    )
    st.dataframe(diag_table, use_container_width=True)

    param_frame = pd.DataFrame.from_dict(diag.parameter_pvalues, orient="index", columns=["p-value"])
    param_frame["Pass"] = param_frame["p-value"].apply(lambda value: bool(value < 0.05) if np.isfinite(value) else False)
    st.dataframe(param_frame, use_container_width=True)

    candidate_frame = _optimization_candidates_frame(report)
    st.dataframe(candidate_frame, use_container_width=True)

    if report.walk_forward:
        st.subheader("Walk-forward validation")
        _render_walk_forward_metrics(report.walk_forward)



def create_financial_chart(df: pd.DataFrame, symbol: str, interval: str) -> go.Figure:
    """
    Create professional financial chart with SuperTrend AI following Plotly best practices.
    
    Based on Plotly Financial Charts documentation:
    https://plotly.com/python/financial-charts/
    
    Args:
        df: DataFrame with OHLCV data and SuperTrend AI indicators
        symbol: Stock symbol for title
        interval: Time interval for title
    
    Returns:
        Plotly figure with professional financial chart
    """
    # Ensure we have the required columns
    required_cols = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
    if not all(col in df.columns for col in required_cols):
        raise ValueError(f"DataFrame must contain columns: {required_cols}")
    
    # Create subplots: Price + Volume + Performance (if available)
    has_performance = 'perf_ama' in df.columns or 'perf_index' in df.columns
    has_supertrend = 'supertrend' in df.columns and 'super_trend' in df.columns
    
    if has_performance:
        fig = make_subplots(
            rows=3, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.02,
            row_heights=[0.6, 0.2, 0.2],
            subplot_titles=(f'{symbol} Price Chart', 'Volume', 'Performance Index')
        )
    else:
        fig = make_subplots(
            rows=2, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.03,
            row_heights=[0.7, 0.3],
            subplot_titles=(f'{symbol} Price Chart', 'Volume')
        )
    
    # 1. Candlestick chart
    fig.add_trace(
        go.Candlestick(
            x=df['timestamp'],
            open=df['open'],
            high=df['high'],
            low=df['low'],
            close=df['close'],
            name='OHLC',
            increasing_line_color='#10b981',
            decreasing_line_color='#ef5350',
            hovertext=[f"Date: {ts}<br>O: ${o:.2f}<br>H: ${h:.2f}<br>L: ${l:.2f}<br>C: ${c:.2f}" 
                       for ts, o, h, l, c in zip(df['timestamp'], df['open'], df['high'], df['low'], df['close'])]
        ),
        row=1, col=1
    )
    
    # 2. SuperTrend overlay (if available)
    if has_supertrend:
        fig.add_trace(
            go.Scatter(
                x=df['timestamp'],
                y=df['supertrend'],
                mode='lines',
                name='SuperTrend AI',
                line=dict(color='#2196f3', width=2),
                hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>' +
                             'SuperTrend: $%{y:.2f}<br>' +
                             '<extra></extra>'
            ),
            row=1, col=1
        )
        
        # 3. Trend background coloring
        for i in range(len(df)-1):
            if df['super_trend'].iloc[i] == 1:  # Bullish
                fig.add_vrect(
                    x0=df['timestamp'].iloc[i], 
                    x1=df['timestamp'].iloc[i+1],
                    fillcolor="rgba(0, 255, 0, 0.05)",
                    layer="below", 
                    line_width=0,
                    row=1, col=1
                )
            else:  # Bearish
                fig.add_vrect(
                    x0=df['timestamp'].iloc[i], 
                    x1=df['timestamp'].iloc[i+1],
                    fillcolor="rgba(255, 0, 0, 0.05)",
                    layer="below", 
                    line_width=0,
                    row=1, col=1
                )
    
    # 4. Volume bars with color coding
    colors = ['#10b981' if df['close'].iloc[i] >= df['open'].iloc[i] else '#ef5350' 
              for i in range(len(df))]
    fig.add_trace(
        go.Bar(
            x=df['timestamp'],
            y=df['volume'],
            name='Volume',
            marker_color=colors,
            showlegend=False,
            hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>' +
                         'Volume: %{y:,.0f}<br>' +
                         '<extra></extra>'
        ),
        row=2, col=1
    )
    
    # 5. Performance indicator (if available)
    if has_performance:
        perf_col = 'perf_ama' if 'perf_ama' in df.columns else 'perf_index'
        fig.add_trace(
            go.Scatter(
                x=df['timestamp'],
                y=df[perf_col],
                mode='lines',
                name='Performance',
                line=dict(color='#9c27b0', width=1.5),
                fill='tozeroy',
                fillcolor='rgba(156, 39, 176, 0.1)',
                hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>' +
                             'Performance: %{y:.4f}<br>' +
                             '<extra></extra>'
            ),
            row=3, col=1
        )
    
    # 6. Add current values annotation (if SuperTrend available)
    if has_supertrend:
        latest = df.iloc[-1]
        fig.add_annotation(
            x=latest['timestamp'],
            y=latest['close'],
            text=f"${latest['close']:.2f}<br>ST: ${latest['supertrend']:.2f}",
            showarrow=True,
            arrowhead=2,
            bgcolor="white",
            bordercolor="#2196f3",
            borderwidth=2,
            row=1, col=1
        )
    
    # 7. Layout improvements
    fig.update_layout(
        title=f'{symbol} - {interval} with SuperTrend AI',
        xaxis_rangeslider_visible=False,
        height=800 if has_performance else 600,
        hovermode='x unified',
        template='plotly_white',
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1
        )
    )
    
    # 8. Add range selector
    fig.update_xaxes(
        rangeselector=dict(
            buttons=list([
                dict(count=1, label="1d", step="day", stepmode="backward"),
                dict(count=7, label="1w", step="day", stepmode="backward"),
                dict(count=1, label="1m", step="month", stepmode="backward"),
                dict(count=3, label="3m", step="month", stepmode="backward"),
                dict(step="all", label="All")
            ])
        ),
        row=1, col=1
    )
    
    # 9. Y-axis formatting
    fig.update_yaxes(title_text="Price ($)", row=1, col=1)
    fig.update_yaxes(title_text="Volume", row=2, col=1)
    if has_performance:
        fig.update_yaxes(title_text="Performance", row=3, col=1)
    
    return fig


def _plot_price_history(history: pd.DataFrame, start_date: Optional[date] = None, end_date: Optional[date] = None, symbol: str = "") -> go.Figure:
    """
    Plot price history with actual vs requested date range information.
    
    Args:
        history: DataFrame with timestamp and close columns
        start_date: Requested start date (optional, for display)
        end_date: Requested end date (optional, for display)
        symbol: Stock symbol (optional, for title)
    
    Returns:
        Plotly figure
    """
    frame = history.sort_values("timestamp")
    
    # Get actual date range from data
    actual_start = frame["timestamp"].min()
    actual_end = frame["timestamp"].max()
    
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=frame["timestamp"],
            y=frame["close"],
            name="Close Price",
            line=dict(color="#2563eb", width=2),
            mode="lines",
            hovertemplate="Date: %{x}<br>Price: $%{y:.2f}<extra></extra>"
        )
    )
    
    # Build title with date range info
    title_parts = []
    if symbol:
        title_parts.append(f"{symbol} Price History")
    else:
        title_parts.append("Price History")
    
    # Show actual data range
    title_parts.append(f"<br><sub>Data: {actual_start.strftime('%Y-%m-%d')} to {actual_end.strftime('%Y-%m-%d')} ({len(frame)} bars)</sub>")
    
    # Show if requested range differs from actual
    if start_date and end_date:
        requested_start = pd.Timestamp(start_date)
        requested_end = pd.Timestamp(end_date)
        if actual_start > requested_start or actual_end < requested_end:
            title_parts.append(f"<br><sub style='color:orange;'>⚠️ Requested: {start_date} to {end_date}</sub>")
    
    fig.update_layout(
        margin=dict(l=0, r=0, t=80, b=0),
        title=dict(text="".join(title_parts), font=dict(size=16)),
        xaxis_title="Date",
        yaxis_title="Price ($)",
        hovermode="x unified"
    )
    
    return fig


def _plot_predictions(predictions: pd.DataFrame) -> go.Figure:
    frame = predictions.sort_values("timestamp")
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=frame["timestamp"],
            y=frame["target"],
            name="Actual",
            line=dict(color="#0ea5e9"),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=frame["timestamp"],
            y=frame["prediction"],
            name="Prediction",
            line=dict(color="#f97316"),
        )
    )
    fig.update_layout(margin=dict(l=0, r=0, t=40, b=0), title="Model Predictions vs Actuals")
    return fig


def _plot_enhanced_predictions(
    predictions: pd.DataFrame,
    metrics: dict,
    show_residuals: bool = True
) -> tuple[go.Figure, go.Figure | None]:
    """
    Create enhanced prediction visualizations with metrics and optional residuals.
    
    Args:
        predictions: DataFrame with timestamp, target, prediction columns
        metrics: Dictionary with mae, rmse, r2 metrics
        show_residuals: Whether to create residual analysis plot
    
    Returns:
        Tuple of (main_figure, residual_figure)
    """
    frame = predictions.sort_values("timestamp").reset_index(drop=True)
    
    # Main prediction chart
    fig = go.Figure()
    
    # Actual values
    fig.add_trace(
        go.Scatter(
            x=frame["timestamp"],
            y=frame["target"],
            name="Actual Price",
            line=dict(color="#10b981", width=2),
            mode="lines",
        )
    )
    
    # Predicted values
    fig.add_trace(
        go.Scatter(
            x=frame["timestamp"],
            y=frame["prediction"],
            name="XGBoost Prediction",
            line=dict(color="#f97316", width=2, dash="dash"),
            mode="lines",
        )
    )
    
    # Add confidence band (±1 std of residuals)
    residuals = frame["target"] - frame["prediction"]
    std_residual = residuals.std()
    
    fig.add_trace(
        go.Scatter(
            x=pd.concat([frame["timestamp"], frame["timestamp"].iloc[::-1]]),
            y=pd.concat([
                frame["prediction"] + std_residual,
                (frame["prediction"] - std_residual).iloc[::-1],
            ]),
            fill="toself",
            fillcolor="rgba(249,115,22,0.1)",
            line=dict(color="rgba(0,0,0,0)"),
            name="±1σ Prediction Band",
            showlegend=True,
        )
    )
    
    # Add metric annotations
    annotation_text = (
        f"<b>Model Performance</b><br>"
        f"MAE: {metrics.get('mae', 0):.2f}<br>"
        f"RMSE: {metrics.get('rmse', 0):.2f}<br>"
        f"R²: {metrics.get('r2', 0):.4f}"
    )
    
    fig.add_annotation(
        text=annotation_text,
        xref="paper", yref="paper",
        x=0.02, y=0.98,
        showarrow=False,
        bgcolor="rgba(0,0,0,0)",  # Transparent
        bordercolor="rgba(0,0,0,0)",  # No border
        borderwidth=0,
        font=dict(size=11),
        align="left",
        xanchor="left",
        yanchor="top",
    )
    
    fig.update_layout(
        title="Enhanced XGBoost Predictions with Confidence Bands",
        xaxis_title="Date",
        yaxis_title="Price ($)",
        hovermode="x unified",
        height=520,
        margin=dict(l=0, r=0, t=60, b=0),
    )
    
    # Residual analysis plot
    residual_fig = None
    if show_residuals:
        residual_fig = go.Figure()
        
        # Residuals scatter
        residual_fig.add_trace(
            go.Scatter(
                x=frame["timestamp"],
                y=residuals,
                mode="markers",
                name="Residuals",
                marker=dict(
                    color=residuals,
                    colorscale="RdYlGn_r",
                    size=6,
                    showscale=True,
                    colorbar=dict(title="Residual"),
                ),
            )
        )
        
        # Zero line
        residual_fig.add_hline(
            y=0,
            line_dash="dash",
            line_color="gray",
            annotation_text="Perfect Prediction",
        )
        
        # ±1σ bands
        residual_fig.add_hline(
            y=std_residual,
            line_dash="dot",
            line_color="red",
            opacity=0.5,
        )
        residual_fig.add_hline(
            y=-std_residual,
            line_dash="dot",
            line_color="red",
            opacity=0.5,
        )
        
        residual_fig.update_layout(
            title="Prediction Residuals Analysis",
            xaxis_title="Date",
            yaxis_title="Residual (Actual - Predicted)",
            hovermode="x unified",
            height=320,
            margin=dict(l=0, r=0, t=40, b=0),
        )
    
    return fig, residual_fig


def _plot_feature_importance(feature_importance: pd.DataFrame, top_n: int = 15) -> go.Figure:
    """
    Create feature importance bar chart.
    
    Args:
        feature_importance: DataFrame with 'feature' and 'importance' columns
        top_n: Number of top features to display
    
    Returns:
        Plotly figure
    """
    # Sort and select top features
    df = feature_importance.sort_values('importance', ascending=True).tail(top_n)
    
    # Create color scale based on importance
    colors = df['importance'].values
    
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=df['importance'],
            y=df['feature'],
            orientation='h',
            marker=dict(
                color=colors,
                colorscale='Viridis',
                showscale=True,
                colorbar=dict(title="Importance"),
            ),
            text=[f"{val:.4f}" for val in df['importance']],
            textposition='auto',
        )
    )
    
    fig.update_layout(
        title=f"Top {top_n} Most Important Features",
        xaxis_title="Feature Importance",
        yaxis_title="Feature",
        height=400 + (top_n * 15),  # Dynamic height based on features
        margin=dict(l=0, r=0, t=40, b=0),
        showlegend=False,
    )
    
    return fig


def _plot_forecast(history: pd.DataFrame, forecast: pd.DataFrame, symbol: str = "", interval: str = "") -> go.Figure:
    """
    Create forecast chart with error handling and improved styling.
    
    Args:
        history: Historical price data
        forecast: Forecast data
        symbol: Stock symbol for title
        interval: Time interval for title
    
    Returns:
        Plotly figure with forecast chart
    """
    try:
        # Validate inputs
        if history.empty or forecast.empty:
            raise ValueError("History or forecast data is empty")
        
        # Ensure timestamp columns exist and are datetime
        if 'timestamp' not in history.columns or 'timestamp' not in forecast.columns:
            raise ValueError("Missing timestamp columns")
        
        if not pd.api.types.is_datetime64_any_dtype(history['timestamp']):
            history['timestamp'] = pd.to_datetime(history['timestamp'])
        if not pd.api.types.is_datetime64_any_dtype(forecast['timestamp']):
            forecast['timestamp'] = pd.to_datetime(forecast['timestamp'])
        
        hist_tail = history.sort_values("timestamp").tail(200)
        fig = go.Figure()
        
        # Historical data with improved hover template
        fig.add_trace(
            go.Scatter(
                x=hist_tail["timestamp"],
                y=hist_tail["close"],
                name="Recent Close",
                line=dict(color="#10b981", width=2),
                hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>Price: $%{y:.2f}<extra></extra>'
            )
        )
        
        # Forecast mean with improved hover template
        fig.add_trace(
            go.Scatter(
                x=forecast["timestamp"],
                y=forecast["mean"],
                name="Forecast Mean",
                line=dict(color="#ef4444", width=2, dash='dash'),
                hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>Forecast: $%{y:.2f}<extra></extra>'
            )
        )
        
        # Volatility band with improved styling
        if 'volatility' in forecast.columns:
            fig.add_trace(
                go.Scatter(
                    x=pd.concat([forecast["timestamp"], forecast["timestamp"].iloc[::-1]]),
                    y=pd.concat([
                        forecast["mean"] + forecast["volatility"],
                        (forecast["mean"] - forecast["volatility"]).iloc[::-1],
                    ]),
                    fill="toself",
                    fillcolor="rgba(239,68,68,0.15)",
                    line=dict(color="rgba(0,0,0,0)"),
                    name="Volatility Band",
                    showlegend=True,
                    hovertemplate='<b>%{x|%Y-%m-%d %H:%M}</b><br>Volatility Band: $%{y:.2f}<extra></extra>'
                )
            )
        
        title_text = f'{symbol} - {interval} ARIMA-GARCH Forecast' if symbol and interval else 'ARIMA-GARCH Forecast'
        fig.update_layout(
            margin=dict(l=0, r=0, t=40, b=0), 
            title=title_text,
            template='plotly_white',
            hovermode='x unified'
        )
        
        # Add range selector
        fig.update_xaxes(
            rangeselector=dict(
                buttons=list([
                    dict(count=1, label="1D", step="day", stepmode="backward"),
                    dict(count=7, label="1W", step="day", stepmode="backward"),
                    dict(count=1, label="1M", step="month", stepmode="backward"),
                    dict(step="all", label="All")
                ])
            )
        )
        
        return fig
        
    except Exception as e:
        print(f"Error creating forecast chart: {e}")
        # Return fallback chart
        fallback_fig = go.Figure()
        fallback_fig.add_trace(go.Scatter(
            x=[0, 1, 2, 3, 4],
            y=[0, 1, 2, 1, 0],
            mode='lines',
            name='Forecast Error',
            line=dict(color='#ef5350', width=2)
        ))
        fallback_fig.update_layout(
            title=f'{symbol} - {interval} Forecast Error' if symbol and interval else 'Forecast Error',
            height=500,
            template='plotly_white'
        )
        return fallback_fig


def _render_leakage_report(report) -> None:
    if report.issues:
        st.error("\n".join(report.issues))
    if report.warnings:
        st.warning("\n".join(report.warnings))
    if not report.issues and not report.warnings:
        st.success("Leakage checks passed with no issues detected.")


def render_arima_garch_classifier() -> None:
    """Render the ARIMA-GARCH stock classification section."""
    st.header("📊 ARIMA-GARCH Stock Classifier")
    st.write("Automatically classify stocks and route to appropriate forecasting model based on volatility regime.")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        ticker = st.text_input("Stock Ticker", value="CRWD", key="classifier_ticker")
    
    with col2:
        test_size = st.slider("Test Set Size (days)", 10, 30, 15, key="classifier_test_size")
    
    with col3:
        significance = st.number_input("Significance Level", 0.01, 0.10, 0.05, step=0.01, key="classifier_sig")
    
    if st.button("🚀 Run ARIMA-GARCH Classification", use_container_width=True):
        with st.spinner("Running 9-step ARIMA-GARCH protocol..."):
            try:
                classifier = ProductionStockClassifier(significance_level=significance)
                
                # Try to find data file for the ticker
                data_dir = Path(__file__).parent.parent
                data_files = list(data_dir.glob(f"{ticker}*.csv"))
                
                if not data_files:
                    st.error(f"No CSV file found for {ticker} in project directory")
                    return
                
                data_path = data_files[0]
                st.caption(f"Loading data from: {data_path.name}")
                
                result = classifier.classify_and_forecast(
                    ticker=ticker,
                    data_path=data_path,
                    test_size=test_size
                )
                
                if result is None:
                    st.error("Classification failed. Please check the data format.")
                    return
                
                # Display classification result
                st.subheader("📈 Classification Result")
                
                col1, col2, col3, col4 = st.columns(4)
                
                classification = result['classification']
                classification_emoji = "🟢" if classification == "STABLE" else "🔴"
                
                col1.metric(
                    f"{classification_emoji} Classification",
                    classification,
                    f"p={result['arch_p_value']:.4f}"
                )
                col2.metric("Model Selected", result['model'])
                col3.metric("ARCH-LM Statistic", f"{result['arch_lm_statistic']:.2f}")
                col4.metric("Observations", f"{result['n_observations']}")
                
                # Forecast metrics
                st.subheader("📊 Forecast Performance Metrics")
                
                metrics = result['metrics']
                col1, col2, col3, col4 = st.columns(4)
                
                col1.metric("RMSE", f"{metrics['rmse']:.4f}", "Root Mean Squared Error")
                col2.metric("MAE", f"{metrics['mae']:.4f}", "Mean Absolute Error")
                col3.metric("ME", f"{metrics['me']:.4f}", "Mean Error")
                col4.metric("MPE", f"{metrics['mpe']:.4f}%", "Mean Percentage Error")
                
                # Model details
                st.subheader("🔧 Model Configuration")
                
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    st.write("**ARIMA Order:**")
                    st.code(f"ARIMA{result['arima_order']}", language="text")
                
                with col2:
                    st.write("**Training Set:**")
                    st.code(f"{result['n_train']} observations", language="text")
                
                with col3:
                    st.write("**Test Set:**")
                    st.code(f"{result['n_test']} observations", language="text")
                
                if result['garch_order'] is not None:
                    st.write("**GARCH Order:**")
                    st.code(f"GARCH{result['garch_order']}", language="text")
                
                # Interpretation
                st.subheader("💡 Interpretation")
                
                if classification == "HIGH_VOLATILITY":
                    st.success(
                        "✅ **GARCH Model Applied**: Volatility clustering detected at p < 0.05. "
                        "Use forecast confidence intervals for risk management and hedging decisions."
                    )
                    
                    st.info(
                        "**What this means:**\n"
                        "- Stock exhibits conditional heteroscedasticity (ARCH effects)\n"
                        "- Volatility is not constant over time\n"
                        "- ARIMA-GARCH captures volatility clustering\n"
                        "- Confidence intervals widen/narrow based on market conditions"
                    )
                else:
                    st.info(
                        "✅ **ARIMA-Only Model**: No significant volatility clustering detected (p ≥ 0.05). "
                        "Simpler ARIMA model is sufficient for forecasting."
                    )
                    
                    st.info(
                        "**What this means:**\n"
                        "- Stock exhibits relatively stable variance (homoscedastic)\n"
                        "- No significant ARCH effects detected\n"
                        "- Simpler ARIMA model is appropriate\n"
                        "- Constant confidence intervals across forecast horizon"
                    )
                
                # Display diagnostic plots if available
                st.subheader("📉 Diagnostic Plots")
                
                diag_plot = Path("arima_residual_diagnostics.png")
                if diag_plot.exists():
                    st.image(str(diag_plot), caption="ARIMA Residual Diagnostics")
                else:
                    st.warning("Diagnostic plot not found (normal if plots not saved)")
                
                # Summary statistics
                st.subheader("📋 Summary Statistics")
                
                summary_data = {
                    'Metric': [
                        'Classification',
                        'ARCH-LM Statistic',
                        'ARCH p-value',
                        'Model',
                        'RMSE',
                        'MAE',
                        'Total Observations',
                        'Training Set',
                        'Test Set'
                    ],
                    'Value': [
                        classification,
                        f"{result['arch_lm_statistic']:.4f}",
                        f"{result['arch_p_value']:.6f}",
                        result['model'],
                        f"{metrics['rmse']:.6f}",
                        f"{metrics['mae']:.6f}",
                        result['n_observations'],
                        result['n_train'],
                        result['n_test']
                    ]
                }
                
                summary_df = pd.DataFrame(summary_data)
                st.dataframe(summary_df, use_container_width=True, hide_index=True)
                
            except Exception as e:
                st.error(f"❌ Classification failed: {str(e)}")
                import traceback
                with st.expander("View error details"):
                    st.code(traceback.format_exc())


# ============================================================================
# TAB RENDER FUNCTIONS
# ============================================================================

def _render_data_overview(history: pd.DataFrame, symbol: str, interval: str, 
                          start_date: date, end_date: date) -> None:
    """
    Tab 1: Data Overview
    Purpose: Provide immediate market context with comprehensive data quality analysis
    """
    st.header("📊 Data Overview")
    st.caption(f"Market data for **{symbol}** from {start_date} to {end_date} ({interval} interval)")
    
    # === SECTION 1: QUICK STATISTICS ===
    st.subheader("📈 Quick Statistics")
    
    current_price = history['close'].iloc[-1]
    open_price = history['open'].iloc[0]
    high_price = history['high'].max()
    low_price = history['low'].min()
    total_volume = history['volume'].sum()
    avg_volume = history['volume'].mean()
    price_change = current_price - open_price
    price_change_pct = (price_change / open_price) * 100
    
    # Daily metrics
    if len(history) > 1:
        returns = history['close'].pct_change().dropna()
        daily_volatility = returns.std()
        avg_daily_return = returns.mean()
        max_gain = returns.max()
        max_loss = returns.min()
    else:
        daily_volatility = 0
        avg_daily_return = 0
        max_gain = 0
        max_loss = 0
    
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric(
            "Current Price", 
            f"${current_price:.2f}", 
            delta=f"{price_change:+.2f} ({price_change_pct:+.2f}%)",
            help="Latest closing price with period change"
        )
        st.caption(f"Period Range: ${low_price:.2f} - ${high_price:.2f}")
    
    with col2:
        st.metric(
            "Period High", 
            f"${high_price:.2f}",
            help="Highest price in selected period"
        )
        high_date = history.loc[history['high'] == high_price, 'timestamp'].iloc[0]
        st.caption(f"On {high_date.strftime('%Y-%m-%d')}")
    
    with col3:
        st.metric(
            "Period Low", 
            f"${low_price:.2f}",
            help="Lowest price in selected period"
        )
        low_date = history.loc[history['low'] == low_price, 'timestamp'].iloc[0]
        st.caption(f"On {low_date.strftime('%Y-%m-%d')}")
    
    with col4:
        st.metric(
            "Avg Volume", 
            f"{avg_volume:,.0f}",
            help="Average daily trading volume"
        )
        st.caption(f"Total: {total_volume:,.0f}")
    
    with col5:
        st.metric(
            "Data Points", 
            f"{len(history):,}",
            help="Number of bars in dataset"
        )
        volatility_pct = daily_volatility * 100
        st.caption(f"Volatility: {volatility_pct:.2f}%")
    
    st.divider()
    
    # === SECTION 2: PRICE MOVEMENTS ===
    st.subheader("💹 Price Movement Analysis")
    
    move_col1, move_col2, move_col3, move_col4, move_col5 = st.columns(5)
    
    move_col1.metric(
        "Avg Daily Return",
        f"{avg_daily_return*100:.3f}%",
        help="Average daily percentage change"
    )
    
    move_col2.metric(
        "Best Day",
        f"{max_gain*100:+.2f}%",
        delta="Gain",
        delta_color="normal",
        help="Largest single-day gain"
    )
    
    move_col3.metric(
        "Worst Day",
        f"{max_loss*100:.2f}%",
        delta="Loss",
        delta_color="inverse",
        help="Largest single-day loss"
    )
    
    # Price range percentage
    price_range_pct = ((high_price - low_price) / low_price) * 100
    move_col4.metric(
        "Price Range",
        f"{price_range_pct:.2f}%",
        help="High to low percentage range"
    )
    
    # Trend direction
    trend_direction = "📈 Uptrend" if price_change > 0 else "📉 Downtrend"
    move_col5.metric(
        "Trend",
        trend_direction,
        help="Overall period trend direction"
    )
    
    st.divider()
    
    # === SECTION 3: PRICE CHART ===
    st.subheader("� Price History")
    
    # Use improved financial chart with SuperTrend AI
    price_fig = safe_chart_creation(create_financial_chart, history, symbol, interval)
    
    st.plotly_chart(price_fig, use_container_width=True, key=f"price_history_chart_{symbol}_{interval}")
    
    # Chart summary
    chart_col1, chart_col2, chart_col3 = st.columns(3)
    chart_col1.info(f"📅 **Date Range:** {history['timestamp'].min().strftime('%Y-%m-%d')} to {history['timestamp'].max().strftime('%Y-%m-%d')}")
    chart_col2.info(f"⏱️ **Interval:** {interval}")
    chart_col3.info(f"📊 **Bars:** {len(history):,}")
    
    st.divider()
    
    # === SECTION 4: VOLUME ANALYSIS ===
    st.subheader("📊 Volume Analysis")
    
    volume_fig = go.Figure()
    
    # Color code by price direction
    colors = ['#10b981' if history['close'].iloc[i] >= history['open'].iloc[i] else '#ef5350' 
              for i in range(len(history))]
    
    volume_fig.add_trace(go.Bar(
        x=history['timestamp'],
        y=history['volume'],
        marker=dict(color=colors),
        name='Volume',
        hovertemplate='<b>%{x}</b><br>Volume: %{y:,.0f}<br><extra></extra>'
    ))
    
    volume_fig.update_layout(
        title=f"{symbol} Trading Volume Over Time",
        xaxis_title="Date",
        yaxis_title="Volume",
        hovermode='x unified',
        height=350,
        showlegend=False
    )
    
    st.plotly_chart(volume_fig, use_container_width=True, key=f"volume_analysis_chart_{symbol}_{interval}")
    
    # Volume statistics
    vol_col1, vol_col2, vol_col3, vol_col4, vol_col5 = st.columns(5)
    
    vol_std = history['volume'].std()
    vol_min = history['volume'].min()
    vol_max = history['volume'].max()
    
    # Volume trend (last 20% vs first 20%)
    split_point = len(history) // 5
    recent_avg = history['volume'].tail(split_point).mean()
    early_avg = history['volume'].head(split_point).mean()
    vol_trend = ((recent_avg - early_avg) / early_avg) * 100 if early_avg > 0 else 0
    
    vol_col1.metric("Avg Volume", f"{avg_volume:,.0f}")
    vol_col2.metric("Max Volume", f"{vol_max:,.0f}")
    vol_col3.metric("Min Volume", f"{vol_min:,.0f}")
    vol_col4.metric("Std Dev", f"{vol_std:,.0f}")
    vol_col5.metric("Volume Trend", f"{vol_trend:+.1f}%", help="Recent vs early period volume change")
    
    st.divider()
    
    # === SECTION 5: DATA QUALITY ===
    st.subheader("🔍 Data Quality Checks")
    
    # Check for missing data
    missing_data = history.isnull().sum()
    total_missing = missing_data.sum()
    
    # Check for gaps in timestamps
    if len(history) > 1:
        time_diffs = history['timestamp'].diff().dropna()
        expected_diff = time_diffs.mode()[0] if len(time_diffs) > 0 else pd.Timedelta(days=1)
        gaps = (time_diffs > expected_diff * 1.5).sum()
    else:
        gaps = 0
    
    # Check for zero volume days
    zero_volume_days = (history['volume'] == 0).sum()
    
    # Check for suspicious prices (high == low)
    no_movement_days = (history['high'] == history['low']).sum()
    
    quality_col1, quality_col2, quality_col3, quality_col4 = st.columns(4)
    
    with quality_col1:
        if total_missing == 0:
            st.success("✅ No Missing Data")
        else:
            st.warning(f"⚠️ {total_missing} Missing Values")
    
    with quality_col2:
        if gaps == 0:
            st.success("✅ No Time Gaps")
        else:
            st.warning(f"⚠️ {gaps} Time Gaps Detected")
    
    with quality_col3:
        if zero_volume_days == 0:
            st.success("✅ All Days Have Volume")
        else:
            st.info(f"ℹ️ {zero_volume_days} Days with Zero Volume")
    
    with quality_col4:
        no_movement_pct = (no_movement_days / len(history)) * 100
        if no_movement_pct < 5:
            st.success(f"✅ {no_movement_days} No-Movement Days")
        else:
            st.warning(f"⚠️ {no_movement_days} Days with No Price Movement")
    
    st.divider()
    
    # === SECTION 6: RAW DATA TABLE ===
    st.subheader("📋 Raw Data")
    
    with st.expander("🔍 View Full Dataset", expanded=False):
        # Display options
        display_col1, display_col2 = st.columns([1, 3])
        
        with display_col1:
            num_rows = st.selectbox(
                "Rows to display",
                options=[50, 100, 200, 500, "All"],
                index=1,
                help="Select number of most recent rows to display"
            )
        
        with display_col2:
            st.caption(f"📊 Total rows: {len(history):,} | Columns: {len(history.columns)}")
        
        # Display dataframe
        if num_rows == "All":
            display_df = history
        else:
            display_df = history.tail(num_rows)
        
        st.dataframe(
            display_df[['timestamp', 'open', 'high', 'low', 'close', 'volume']],
            use_container_width=True,
            height=400
        )
        
        # Data statistics
        st.markdown("**📊 Data Statistics:**")
        stats_df = history[['open', 'high', 'low', 'close', 'volume']].describe()
        st.dataframe(stats_df, use_container_width=True)
        
        # CSV Download
        csv_data = history.to_csv(index=False)
        st.download_button(
            label="💾 Download Full Dataset (CSV)",
            data=csv_data,
            file_name=f"{symbol}_{interval}_{start_date}_{end_date}.csv",
            mime="text/csv",
            help="Download complete dataset including all columns"
        )


def _render_technical_analysis(history: pd.DataFrame, use_enhanced_chart: bool,
                               show_volume: bool, show_rsi: bool, show_macd: bool,
                               forecast: Optional[pd.DataFrame], symbol: str = "", interval: str = "") -> None:
    """
    Tab 2: Technical Analysis
    Purpose: Comprehensive technical indicator analysis and pattern recognition
    """
    st.header("📈 Technical Analysis")
    st.caption("Advanced charting with technical indicators and pattern recognition")
    
    # Calculate technical indicators
    history_with_indicators = calculate_technical_indicators(history.copy())
    
    # === SECTION 1: SUPERTREND AI ANALYSIS ===
    if 'supertrend' in history_with_indicators.columns and hasattr(st.session_state, 'supertrend_info'):
        st.subheader("🤖 SuperTrend AI Analysis")
        st.caption("AI-powered trend detection with K-means clustering optimization")
        
        # SuperTrend AI Summary Metrics
        current_price = history_with_indicators['close'].iloc[-1]
        current_trend = history_with_indicators['super_trend'].iloc[-1]
        current_st = history_with_indicators['supertrend'].iloc[-1]
        current_factor = history_with_indicators.get('supertrend_factor', [0]).iloc[-1] if 'supertrend_factor' in history_with_indicators.columns else 0
        current_perf = history_with_indicators.get('perf_ama', [0]).iloc[-1] if 'perf_ama' in history_with_indicators.columns else 0
        
        st_col1, st_col2, st_col3, st_col4 = st.columns(4)
        
        with st_col1:
            trend_emoji = "🟢" if current_trend == 1 else "🔴"
            trend_text = "Bullish" if current_trend == 1 else "Bearish"
            st.metric("Current Trend", f"{trend_emoji} {trend_text}")
        
        with st_col2:
            st.metric("SuperTrend Level", f"${current_st:.2f}")
        
        with st_col3:
            st.metric("Optimal Factor", f"{current_factor:.2f}")
        
        with st_col4:
            st.metric("Performance Index", f"{current_perf:.4f}")
        
        # Recent Signals (moved above Cluster Analysis) - Collapsible
        if 'signal_metrics' in st.session_state.supertrend_info:
            signal_df = st.session_state.supertrend_info['signal_metrics']
            if not signal_df.empty:
                with st.expander("📊 Recent Signals", expanded=False):
                    # Sort by timestamp newest to oldest, then take the first 10
                    if 'timestamp' in signal_df.columns:
                        recent_signals = signal_df.sort_values('timestamp', ascending=False).head(10)
                    else:
                        # Fallback to tail if no timestamp column
                        recent_signals = signal_df.tail(10)
                    st.dataframe(recent_signals, use_container_width=True)
        
        # Cluster Analysis Table - Collapsible
        if 'cluster_diagnostics' in st.session_state.supertrend_info:
            with st.expander("📈 Cluster Analysis", expanded=False):
                cluster_data = []
                for cluster_name, diagnostics in st.session_state.supertrend_info['cluster_diagnostics'].items():
                    cluster_data.append({
                        'Cluster': cluster_name,
                        'Size': diagnostics['size'],
                        'Dispersion': f"{diagnostics['dispersion']:.4f}",
                        'Avg Performance': f"{diagnostics['avg_performance']:.4f}",
                        'Factors': ', '.join([f"{f:.1f}" for f in diagnostics['factors']])
                    })
                
                cluster_df = pd.DataFrame(cluster_data)
                st.dataframe(cluster_df, use_container_width=True)
        
        st.divider()
    
    
    # === SECTION 2: MULTI-PANEL CHART ===
    st.subheader("📊 Multi-Panel Chart")
    
    if use_enhanced_chart:
        # Transform forecast data for chart display (convert log returns to price forecasts)
        forecast_for_chart = None
        if forecast is not None and not forecast.empty:
            current_price = history['close'].iloc[-1]  # Get current price from history
            forecast_for_chart = _prepare_forecast_for_chart(forecast, current_price)
        
        enhanced_chart = safe_chart_creation(
            create_enhanced_chart,
            df=history_with_indicators,
            forecast_df=forecast_for_chart,
            show_volume=show_volume,
            show_rsi=show_rsi,
            show_macd=show_macd,
            symbol=symbol,
            interval=interval
        )
        
        st.plotly_chart(enhanced_chart, use_container_width=True, key=f"enhanced_multi_panel_chart_{symbol}_{interval}")
        
        # Chart controls info
        st.info("💡 **Tip:** Use the range selector buttons (1D, 1W, 1M, etc.) at the bottom of the chart to zoom to different time periods.")
    else:
        # Simple candlestick chart with SMAs
        fig = go.Figure()
        
        fig.add_trace(go.Candlestick(
            x=history_with_indicators['timestamp'],
            open=history_with_indicators['open'],
            high=history_with_indicators['high'],
            low=history_with_indicators['low'],
            close=history_with_indicators['close'],
            name='Price',
            increasing_line_color='#10b981',
            decreasing_line_color='#ef5350'
        ))
        
        # Add SMAs if available
        if 'sma_20' in history_with_indicators.columns:
            fig.add_trace(go.Scatter(
                x=history_with_indicators['timestamp'],
                y=history_with_indicators['sma_20'],
                mode='lines',
                name='SMA 20',
                line=dict(color='#2196f3', width=1)
            ))
        
        if 'sma_50' in history_with_indicators.columns:
            fig.add_trace(go.Scatter(
                x=history_with_indicators['timestamp'],
                y=history_with_indicators['sma_50'],
                mode='lines',
                name='SMA 50',
                line=dict(color='#ff9800', width=1)
            ))
        
        fig.update_layout(
            title="Candlestick Chart with Moving Averages",
            xaxis_title="Date",
            yaxis_title="Price ($)",
            height=600,
            hovermode='x unified'
        )
        
        st.plotly_chart(fig, use_container_width=True, key=f"simple_candlestick_chart_{symbol}_{interval}")
    
    st.divider()
    
    # === SECTION 3: DETAILED INDICATORS PANEL ===
    st.subheader("📊 Detailed Technical Indicators")
    
    ind_col1, ind_col2, ind_col3 = st.columns(3)
    
    # === RSI PANEL ===
    with ind_col1:
        st.markdown("### RSI")
        
        if 'rsi' in history_with_indicators.columns:
            current_rsi = history_with_indicators['rsi'].iloc[-1]
            
            # Status only (compact)
            if current_rsi > 70:
                st.error(f"🔴 Overbought: {current_rsi:.1f}")
            elif current_rsi < 30:
                st.success(f"🟢 Oversold: {current_rsi:.1f}")
            else:
                st.info(f"🔵 Neutral: {current_rsi:.1f}")
            
            # Mini RSI chart (last 50 bars)
            rsi_fig = go.Figure()
            
            recent_data = history_with_indicators.tail(50)
            
            rsi_fig.add_trace(go.Scatter(
                x=recent_data['timestamp'],
                y=recent_data['rsi'],
                mode='lines',
                name='RSI',
                line=dict(color='#2196f3', width=2),
                fill='tozeroy',
                fillcolor='rgba(33, 150, 243, 0.1)'
            ))
            
            # Add threshold lines
            rsi_fig.add_hline(y=70, line_dash="dash", line_color="red", 
                            annotation_text="Overbought (70)",
                            annotation_position="right")
            rsi_fig.add_hline(y=30, line_dash="dash", line_color="green", 
                            annotation_text="Oversold (30)",
                            annotation_position="right")
            rsi_fig.add_hline(y=50, line_dash="dot", line_color="gray", 
                            annotation_text="Neutral (50)",
                            annotation_position="right")
            
            rsi_fig.update_layout(
                height=300,  # Increased from 250
                margin=dict(l=0, r=0, t=30, b=0),
                showlegend=False,
                yaxis=dict(range=[0, 100]),
                title="RSI Trend (Last 50 Bars)"
            )
            
            st.plotly_chart(rsi_fig, use_container_width=True, key=f"rsi_indicator_chart_{symbol}_{interval}")
            
            # Collapsible detailed metrics
            with st.expander("📊 Detailed Metrics", expanded=False):
                rsi_stats_col1, rsi_stats_col2 = st.columns(2)
                rsi_stats_col1.metric("RSI Avg (14)", f"{recent_data['rsi'].mean():.1f}")
                rsi_stats_col2.metric("RSI Range", f"{recent_data['rsi'].min():.1f}-{recent_data['rsi'].max():.1f}")
        else:
            st.warning("RSI not calculated")
    
    # === MACD PANEL ===
    with ind_col2:
        st.markdown("### MACD")
        
        if 'macd' in history_with_indicators.columns and 'macd_signal' in history_with_indicators.columns:
            current_macd = history_with_indicators['macd'].iloc[-1]
            current_signal = history_with_indicators['macd_signal'].iloc[-1]
            current_hist = current_macd - current_signal
            
            # Status only (compact)
            if current_macd > current_signal:
                st.success(f"🟢 Bullish Signal")
            else:
                st.error(f"🔴 Bearish Signal")
            
            # Mini MACD chart
            macd_fig = go.Figure()
            
            recent_data = history_with_indicators.tail(50)
            
            macd_fig.add_trace(go.Scatter(
                x=recent_data['timestamp'],
                y=recent_data['macd'],
                mode='lines',
                name='MACD',
                line=dict(color='#2196f3', width=2)
            ))
            
            macd_fig.add_trace(go.Scatter(
                x=recent_data['timestamp'],
                y=recent_data['macd_signal'],
                mode='lines',
                name='Signal',
                line=dict(color='#ff9800', width=2, dash='dash')
            ))
            
            # Add histogram
            if 'macd_hist' in recent_data.columns:
                colors = ['#10b981' if x >= 0 else '#ef5350' for x in recent_data['macd_hist']]
                macd_fig.add_trace(go.Bar(
                    x=recent_data['timestamp'],
                    y=recent_data['macd_hist'],
                    name='Histogram',
                    marker=dict(color=colors),
                    opacity=0.5
                ))
            
            macd_fig.update_layout(
                height=300,  # Increased from 250
                margin=dict(l=0, r=0, t=30, b=0),
                showlegend=True,
                legend=dict(
                    orientation="h", 
                    yanchor="bottom", 
                    y=1.02, 
                    xanchor="right", 
                    x=1,
                    bgcolor="rgba(0,0,0,0)",  # Transparent
                    bordercolor="rgba(0,0,0,0)"  # No border
                ),
                title="MACD Trend (Last 50 Bars)"
            )
            
            st.plotly_chart(macd_fig, use_container_width=True, key=f"macd_indicator_chart_{symbol}_{interval}")
            
            # Collapsible detailed metrics
            with st.expander("📊 Detailed Metrics", expanded=False):
                macd_col1, macd_col2 = st.columns(2)
                macd_col1.metric("MACD", f"{current_macd:.3f}")
                macd_col2.metric("Signal", f"{current_signal:.3f}")
                st.metric("Histogram", f"{current_hist:.3f}", 
                         delta="Strengthening" if current_hist > 0 else "Weakening")
        else:
            st.warning("MACD not calculated")
    
    # === BOLLINGER BANDS PANEL ===
    with ind_col3:
        st.markdown("### Bollinger Bands")
        
        if 'bb_upper' in history_with_indicators.columns:
            current_price = history_with_indicators['close'].iloc[-1]
            bb_upper = history_with_indicators['bb_upper'].iloc[-1]
            bb_middle = history_with_indicators['bb_middle'].iloc[-1]
            bb_lower = history_with_indicators['bb_lower'].iloc[-1]
            
            # Status only (compact)
            if current_price > bb_upper:
                st.error(f"🔴 Above Upper Band")
            elif current_price < bb_lower:
                st.success(f"🟢 Below Lower Band")
            else:
                # Calculate position within bands
                band_range = bb_upper - bb_lower
                price_position = ((current_price - bb_lower) / band_range) * 100
                st.info(f"🔵 Within Bands ({price_position:.0f}%)")
            
            # Mini BB chart
            bb_fig = go.Figure()
            
            recent_data = history_with_indicators.tail(50)
            
            # Upper band
            bb_fig.add_trace(go.Scatter(
                x=recent_data['timestamp'],
                y=recent_data['bb_upper'],
                mode='lines',
                name='Upper',
                line=dict(color='red', width=1, dash='dash')
            ))
            
            # Middle (SMA)
            bb_fig.add_trace(go.Scatter(
                x=recent_data['timestamp'],
                y=recent_data['bb_middle'],
                mode='lines',
                name='Middle',
                line=dict(color='gray', width=1, dash='dot')
            ))
            
            # Lower band
            bb_fig.add_trace(go.Scatter(
                x=recent_data['timestamp'],
                y=recent_data['bb_lower'],
                mode='lines',
                name='Lower',
                line=dict(color='green', width=1, dash='dash'),
                fill='tonexty',
                fillcolor='rgba(128, 128, 128, 0.1)'
            ))
            
            # Price
            bb_fig.add_trace(go.Scatter(
                x=recent_data['timestamp'],
                y=recent_data['close'],
                mode='lines',
                name='Price',
                line=dict(color='#2196f3', width=2)
            ))
            
            bb_fig.update_layout(
                height=300,  # Increased from 250
                margin=dict(l=0, r=0, t=30, b=0),
                showlegend=True,
                legend=dict(
                    orientation="h", 
                    yanchor="bottom", 
                    y=1.02, 
                    xanchor="right", 
                    x=1,
                    bgcolor="rgba(0,0,0,0)",  # Transparent
                    bordercolor="rgba(0,0,0,0)"  # No border
                ),
                title="Bollinger Bands (Last 50 Bars)"
            )
            
            st.plotly_chart(bb_fig, use_container_width=True, key=f"bollinger_bands_chart_{symbol}_{interval}")
            
            # Collapsible detailed metrics
            with st.expander("📊 Detailed Metrics", expanded=False):
                bb_col1, bb_col2 = st.columns(2)
                bb_col1.metric("Upper Band", f"${bb_upper:.2f}")
                bb_col1.metric("Middle (SMA)", f"${bb_middle:.2f}")
                bb_col2.metric("Lower Band", f"${bb_lower:.2f}")
                bb_col2.metric("Band Width", f"{((bb_upper - bb_lower) / bb_middle) * 100:.2f}%")
        else:
            st.warning("Bollinger Bands not calculated")
    
    st.divider()
    
    # === SECTION 4: TECHNICAL INDICATORS SUMMARY ===
    st.subheader("📊 Indicators Summary")
    
    # Get current values
    current_price = history_with_indicators['close'].iloc[-1]
    
    ind_sum_col1, ind_sum_col2, ind_sum_col3, ind_sum_col4, ind_sum_col5 = st.columns(5)
    
    # RSI Status
    with ind_sum_col1:
        if 'rsi' in history_with_indicators.columns:
            current_rsi = history_with_indicators['rsi'].iloc[-1]
            if current_rsi > 70:
                st.metric("RSI", f"{current_rsi:.1f}", delta="Overbought", delta_color="inverse")
            elif current_rsi < 30:
                st.metric("RSI", f"{current_rsi:.1f}", delta="Oversold", delta_color="normal")
            else:
                st.metric("RSI", f"{current_rsi:.1f}", delta="Neutral", delta_color="off")
        else:
            st.metric("RSI", "N/A")
    
    # MACD Status
    with ind_sum_col2:
        if 'macd' in history_with_indicators.columns and 'macd_signal' in history_with_indicators.columns:
            current_macd = history_with_indicators['macd'].iloc[-1]
            current_signal = history_with_indicators['macd_signal'].iloc[-1]
            macd_diff = current_macd - current_signal
            if current_macd > current_signal:
                st.metric("MACD", f"{macd_diff:.3f}", delta="Bullish", delta_color="normal")
            else:
                st.metric("MACD", f"{macd_diff:.3f}", delta="Bearish", delta_color="inverse")
        else:
            st.metric("MACD", "N/A")
    
    # Bollinger Bands Status
    with ind_sum_col3:
        if 'bb_upper' in history_with_indicators.columns:
            bb_upper = history_with_indicators['bb_upper'].iloc[-1]
            bb_lower = history_with_indicators['bb_lower'].iloc[-1]
            bb_width = ((bb_upper - bb_lower) / current_price) * 100
            
            if current_price > bb_upper:
                st.metric("BB Position", "Upper", delta=f"Width: {bb_width:.2f}%", delta_color="inverse")
            elif current_price < bb_lower:
                st.metric("BB Position", "Lower", delta=f"Width: {bb_width:.2f}%", delta_color="normal")
            else:
                st.metric("BB Position", "Middle", delta=f"Width: {bb_width:.2f}%", delta_color="off")
        else:
            st.metric("BB Position", "N/A")
    
    # SMA Crossover Status
    with ind_sum_col4:
        if 'sma_20' in history_with_indicators.columns and 'sma_50' in history_with_indicators.columns:
            sma_20 = history_with_indicators['sma_20'].iloc[-1]
            sma_50 = history_with_indicators['sma_50'].iloc[-1]
            sma_diff = ((sma_20 - sma_50) / sma_50) * 100
            
            if sma_20 > sma_50:
                st.metric("SMA 20/50", "Golden", delta=f"{sma_diff:+.2f}%", delta_color="normal")
            else:
                st.metric("SMA 20/50", "Death", delta=f"{sma_diff:+.2f}%", delta_color="inverse")
        else:
            st.metric("SMA 20/50", "N/A")
    
    # Trend Strength
    with ind_sum_col5:
        if 'atr' in history_with_indicators.columns:
            current_atr = history_with_indicators['atr'].iloc[-1]
            atr_pct = (current_atr / current_price) * 100
            
            if atr_pct > 3:
                trend_strength = "High Volatility"
            elif atr_pct > 1.5:
                trend_strength = "Moderate"
            else:
                trend_strength = "Low Volatility"
            
            st.metric("ATR", f"{atr_pct:.2f}%", delta=trend_strength, delta_color="off")
        else:
            st.metric("ATR", "N/A")
    
    st.divider()
    
    # === SECTION 5: MOVING AVERAGES ===
    st.subheader("📉 Moving Averages Analysis")
    
    ma_col1, ma_col2, ma_col3, ma_col4 = st.columns(4)
    
    if 'sma_20' in history_with_indicators.columns:
        sma_20 = history_with_indicators['sma_20'].iloc[-1]
        sma_20_vs_price = ((current_price - sma_20) / sma_20) * 100
        ma_col1.metric("SMA 20", f"${sma_20:.2f}", delta=f"{sma_20_vs_price:+.2f}% vs Price")
    
    if 'sma_50' in history_with_indicators.columns:
        sma_50 = history_with_indicators['sma_50'].iloc[-1]
        sma_50_vs_price = ((current_price - sma_50) / sma_50) * 100
        ma_col2.metric("SMA 50", f"${sma_50:.2f}", delta=f"{sma_50_vs_price:+.2f}% vs Price")
    
    if 'sma_200' in history_with_indicators.columns:
        sma_200 = history_with_indicators['sma_200'].iloc[-1]
        sma_200_vs_price = ((current_price - sma_200) / sma_200) * 100
        ma_col3.metric("SMA 200", f"${sma_200:.2f}", delta=f"{sma_200_vs_price:+.2f}% vs Price")
    
    if 'ema_12' in history_with_indicators.columns:
        ema_12 = history_with_indicators['ema_12'].iloc[-1]
        ema_12_vs_price = ((current_price - ema_12) / ema_12) * 100
        ma_col4.metric("EMA 12", f"${ema_12:.2f}", delta=f"{ema_12_vs_price:+.2f}% vs Price")
    
    # Golden Cross / Death Cross Detection
    if 'sma_20' in history_with_indicators.columns and 'sma_50' in history_with_indicators.columns:
        sma_20_now = history_with_indicators['sma_20'].iloc[-1]
        sma_50_now = history_with_indicators['sma_50'].iloc[-1]
        
        if len(history_with_indicators) > 1:
            sma_20_prev = history_with_indicators['sma_20'].iloc[-2]
            sma_50_prev = history_with_indicators['sma_50'].iloc[-2]
            
            # Check for crossover
            if sma_20_prev < sma_50_prev and sma_20_now > sma_50_now:
                st.success("🌟 **Golden Cross Detected!** SMA 20 crossed above SMA 50 - Bullish signal")
            elif sma_20_prev > sma_50_prev and sma_20_now < sma_50_now:
                st.error("💀 **Death Cross Detected!** SMA 20 crossed below SMA 50 - Bearish signal")
            elif sma_20_now > sma_50_now:
                st.info("📈 **Bullish Alignment:** SMA 20 above SMA 50")
            else:
                st.info("📉 **Bearish Alignment:** SMA 20 below SMA 50")
    
    st.divider()
    
    # === SECTION 5: INDICATOR VALUES TABLE ===
    with st.expander("📋 All Indicator Values", expanded=False):
        # Create a summary table of all current indicator values
        indicator_data = []
        
        indicators_to_show = {
            'RSI (14)': 'rsi',
            'MACD': 'macd',
            'MACD Signal': 'macd_signal',
            'MACD Histogram': 'macd_hist',
            'SMA 20': 'sma_20',
            'SMA 50': 'sma_50',
            'SMA 200': 'sma_200',
            'EMA 12': 'ema_12',
            'EMA 26': 'ema_26',
            'BB Upper': 'bb_upper',
            'BB Middle': 'bb_middle',
            'BB Lower': 'bb_lower',
            'ATR': 'atr'
        }
        
        for indicator_name, column_name in indicators_to_show.items():
            if column_name in history_with_indicators.columns:
                current_value = history_with_indicators[column_name].iloc[-1]
                indicator_data.append({
                    'Indicator': indicator_name,
                    'Current Value': f"{current_value:.4f}" if abs(current_value) < 10 else f"{current_value:.2f}",
                    'Status': '✓ Active'
                })
        
        if indicator_data:
            indicators_df = pd.DataFrame(indicator_data)
            st.dataframe(indicators_df, use_container_width=True, hide_index=True)
        else:
            st.warning("No technical indicators calculated")


def _render_ml_predictions(predictions: Optional[pd.DataFrame], metrics: dict,
                           feature_importance: Optional[pd.DataFrame], trainer_mode: str,
                           symbol: str, interval: str) -> None:
    """
    Tab 3: ML Predictions
    Purpose: Show XGBoost forecasts with explainability
    """
    st.header("🤖 ML Predictions")
    st.caption(f"Machine learning forecasts using {trainer_mode}")

    if predictions is None or predictions.empty:
        st.info("No predictions available for the selected configuration.")
        return

    frame = predictions.copy()
    if "timestamp" in frame.columns:
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
        frame = frame.dropna(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
    else:
        frame = frame.reset_index().rename(columns={frame.index.name or "index": "timestamp"})
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
        frame = frame.dropna(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)

    if "target" not in frame.columns or "prediction" not in frame.columns:
        st.warning("Prediction results are missing required columns for evaluation.")
        return

    actual = frame["target"].astype(float)
    predicted = frame["prediction"].astype(float)
    residuals = actual - predicted
    frame["residual"] = residuals
    frame["abs_residual"] = residuals.abs()
    frame["pct_error"] = np.where(actual != 0, (residuals / actual) * 100, np.nan)
    frame["actual_direction"] = np.sign(actual.diff())
    frame["predicted_direction"] = np.sign(predicted.diff())

    metrics_extended = dict(metrics or {})
    metrics_extended.setdefault("mae", float(frame["abs_residual"].mean()))
    metrics_extended.setdefault("rmse", float(np.sqrt((residuals**2).mean())))
    metrics_extended.setdefault("mape", float(np.nanmean(np.abs(frame["pct_error"])) / 100))

    denom = float(((actual - actual.mean()) ** 2).sum())
    if denom > 0:
        r_squared = 1.0 - float(((actual - predicted) ** 2).sum()) / denom
        metrics_extended["r2"] = r_squared
    else:
        metrics_extended.setdefault("r2", float("nan"))

    metrics_extended["median_abs_error"] = float(frame["abs_residual"].median())
    metrics_extended["residual_std"] = float(residuals.std()) if len(residuals) > 1 else 0.0

    direction_mask = frame["actual_direction"].notna() & frame["predicted_direction"].notna()
    if direction_mask.any():
        direction_hits = (frame.loc[direction_mask, "actual_direction"] == frame.loc[direction_mask, "predicted_direction"]).mean()
        metrics_extended["direction_accuracy"] = float(direction_hits)
        up_mask = direction_mask & (frame["predicted_direction"] > 0)
        down_mask = direction_mask & (frame["predicted_direction"] < 0)
        metrics_extended["up_precision"] = float((frame.loc[up_mask, "actual_direction"] > 0).mean()) if up_mask.any() else float("nan")
        metrics_extended["down_precision"] = float((frame.loc[down_mask, "actual_direction"] < 0).mean()) if down_mask.any() else float("nan")
    else:
        metrics_extended.setdefault("direction_accuracy", float("nan"))
        metrics_extended.setdefault("up_precision", float("nan"))
        metrics_extended.setdefault("down_precision", float("nan"))

    latest_prediction = predicted.iloc[-1]
    latest_actual = actual.iloc[-1]
    latest_residual = residuals.iloc[-1]
    latest_pct_error = frame["pct_error"].iloc[-1]
    latest_direction = frame["actual_direction"].iloc[-1]

    st.subheader("Prediction Overview")
    pcol1, pcol2, pcol3, pcol4 = st.columns(4)
    pcol1.metric("Latest Prediction", f"${latest_prediction:.2f}")
    pcol2.metric("Latest Actual", f"${latest_actual:.2f}")
    pcol3.metric("Residual (Actual - Pred)", f"{latest_residual:+.2f}", delta=f"{latest_pct_error:+.2f}%" if np.isfinite(latest_pct_error) else None)
    if np.isfinite(metrics_extended.get("direction_accuracy", np.nan)):
        pcol4.metric("Direction Accuracy", f"{metrics_extended['direction_accuracy'] * 100:.1f}%")
    elif latest_direction == 0:
        pcol4.metric("Direction", "Flat")
    else:
        arrow = "↑" if latest_direction > 0 else "↓"
        pcol4.metric("Latest Direction", arrow)

    st.caption(f"Most recent prediction timestamp: {frame['timestamp'].iloc[-1]}")
    st.divider()

    st.subheader("Model Performance Metrics")
    metrics_rows = [
        ("MAE", metrics_extended.get("mae"), "${:.2f}"),
        ("RMSE", metrics_extended.get("rmse"), "${:.2f}"),
        ("MAPE", metrics_extended.get("mape"), "{:.2f}%", 100),
        ("Median |Error|", metrics_extended.get("median_abs_error"), "${:.2f}"),
        ("Residual σ", metrics_extended.get("residual_std"), "${:.2f}"),
        ("R²", metrics_extended.get("r2"), "{:.4f}"),
    ]

    rows_per_line = 3
    for start in range(0, len(metrics_rows), rows_per_line):
        cols = st.columns(rows_per_line)
        for col, (label, value, fmt, *scale) in zip(cols, metrics_rows[start:start + rows_per_line]):
            if value is None or not np.isfinite(value):
                col.metric(label, "—")
            else:
                multiplier = scale[0] if scale else 1
                col.metric(label, fmt.format(value * multiplier))

    st.divider()

    st.subheader("📈 Predictions vs Actual")
    plot_frame = frame[["timestamp", "target", "prediction"]].copy()
    main_fig, residual_fig = _plot_enhanced_predictions(plot_frame, metrics_extended, show_residuals=True)
    st.plotly_chart(main_fig, use_container_width=True, key=f"prediction_main_chart_{symbol}_{interval}")
    if residual_fig is not None:
        st.plotly_chart(residual_fig, use_container_width=True, key=f"prediction_residual_chart_{symbol}_{interval}")

    st.divider()

    st.subheader("Directional Breakdown")
    dcol1, dcol2, dcol3 = st.columns(3)
    if np.isfinite(metrics_extended.get("direction_accuracy", np.nan)):
        dcol1.metric("Overall Direction Hit Rate", f"{metrics_extended['direction_accuracy'] * 100:.1f}%")
    else:
        dcol1.metric("Overall Direction Hit Rate", "Insufficient data")

    if np.isfinite(metrics_extended.get("up_precision", np.nan)):
        dcol2.metric("Up Move Precision", f"{metrics_extended['up_precision'] * 100:.1f}%")
    else:
        dcol2.metric("Up Move Precision", "—")

    if np.isfinite(metrics_extended.get("down_precision", np.nan)):
        dcol3.metric("Down Move Precision", f"{metrics_extended['down_precision'] * 100:.1f}%")
    else:
        dcol3.metric("Down Move Precision", "—")

    st.divider()

    st.subheader("Rolling Error Profile")
    frame["rolling_mae"] = frame["abs_residual"].rolling(window=10, min_periods=3).mean()
    frame["rolling_bias"] = frame["residual"].rolling(window=10, min_periods=3).mean()
    error_fig = go.Figure()
    error_fig.add_trace(go.Scatter(
        x=frame["timestamp"],
        y=frame["rolling_mae"],
        mode="lines",
        name="Rolling MAE (10)",
        line=dict(color="#6366f1", width=2),
    ))
    error_fig.add_trace(go.Scatter(
        x=frame["timestamp"],
        y=frame["rolling_bias"],
        mode="lines",
        name="Rolling Bias (10)",
        line=dict(color="#f97316", width=2, dash="dot"),
    ))
    error_fig.update_layout(
        xaxis_title="Timestamp",
        yaxis_title="Error",
        hovermode="x unified",
        height=360,
        margin=dict(l=0, r=0, t=40, b=0),
    )
    st.plotly_chart(error_fig, use_container_width=True, key=f"prediction_error_chart_{symbol}_{interval}")

    st.divider()

    st.subheader("Predicted vs Actual Scatter")
    scatter_fig = go.Figure()
    scatter_fig.add_trace(go.Scatter(
        x=actual,
        y=predicted,
        mode="markers",
        name="Predictions",
        marker=dict(
            color=frame["abs_residual"],
            colorscale="Viridis",
            showscale=True,
            colorbar=dict(title="|Residual|"),
            size=6,
            opacity=0.85,
        ),
    ))
    diag_min = min(actual.min(), predicted.min())
    diag_max = max(actual.max(), predicted.max())
    scatter_fig.add_trace(go.Scatter(
        x=[diag_min, diag_max],
        y=[diag_min, diag_max],
        mode="lines",
        name="Ideal Alignment",
        line=dict(color="#9ca3af", dash="dash"),
    ))
    scatter_fig.update_layout(
        xaxis_title="Actual",
        yaxis_title="Predicted",
        height=420,
        margin=dict(l=0, r=0, t=40, b=0),
    )
    st.plotly_chart(scatter_fig, use_container_width=True, key=f"prediction_scatter_chart_{symbol}_{interval}")

    st.divider()

    st.subheader("Most Impactful Features" if feature_importance is not None else "Feature Importance")
    if feature_importance is not None and not feature_importance.empty and trainer_mode == "XGBoost":
        importance_fig = _plot_feature_importance(feature_importance, top_n=15)
        st.plotly_chart(importance_fig, use_container_width=True, key=f"feature_importance_chart_{symbol}_{interval}")
        ai_features = feature_importance[
            feature_importance["feature"].str.contains("supertrend|trend_flag|perf_ama|perf_index", case=False, na=False)
        ]
        if not ai_features.empty:
            st.success(f"✅ {len(ai_features)} SuperTrend AI features contributing to predictions")
    else:
        st.info("Feature importance is unavailable for the current model.")

    st.divider()

    with st.expander("🔍 High Error Observations", expanded=False):
        outliers = frame.nlargest(15, "abs_residual")[
            ["timestamp", "target", "prediction", "residual", "pct_error"]
        ].copy()
        outliers["pct_error"] = outliers["pct_error"].map(lambda val: f"{val:.2f}%" if np.isfinite(val) else "—")
        st.dataframe(outliers, use_container_width=True, hide_index=True)

    with st.expander("📋 View Prediction Data", expanded=False):
        export_frame = frame.drop(columns=["actual_direction", "predicted_direction"], errors="ignore")
        st.dataframe(export_frame.tail(150), use_container_width=True)
        csv_data = export_frame.to_csv(index=False)
        st.download_button(
            label="💾 Download Predictions CSV",
            data=csv_data,
            file_name=f"{symbol}_predictions_{interval}.csv",
            mime="text/csv",
        )


def _render_arima_garch_forecast(history: pd.DataFrame, forecast: Optional[pd.DataFrame],
                                 forecast_report: Optional[dict], symbol: str, interval: str = "") -> None:
    """
    Tab 4: ARIMA-GARCH Forecast
    Purpose: Time series forecasting with volatility modeling
    """
    st.header("🔮 ARIMA-GARCH Forecast")
    st.caption("Time series forecasting with volatility clustering")

    if forecast is None or (isinstance(forecast, pd.DataFrame) and forecast.empty):
        st.info("Forecast not available. Enable ARIMA-GARCH forecast in the analysis settings.")
        return

    frame = forecast.copy()
    if not isinstance(frame.index, pd.DatetimeIndex):
        if "timestamp" in frame.columns:
            frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
            frame = frame.set_index("timestamp")
        else:
            st.warning("Forecast data missing timestamp information.")
            return

    forecast_start = frame.index.min()
    forecast_end = frame.index.max()
    forecast_steps = len(frame)
    current_price = history["close"].iloc[-1]

    mean_col = "mean" if "mean" in frame.columns else (frame.columns[0] if len(frame.columns) > 0 else None)
    vol_col = "volatility" if "volatility" in frame.columns else None

    if mean_col is None:
        st.error("Forecast DataFrame has no recognizable price column.")
        return

    forecast_mean = frame[mean_col]
    forecast_final = forecast_mean.iloc[-1]
    forecast_change = forecast_final - current_price
    forecast_change_pct = (forecast_change / current_price) * 100 if current_price != 0 else 0.0

    st.subheader("Forecast Overview")
    fcol1, fcol2, fcol3, fcol4 = st.columns(4)
    fcol1.metric("Horizon (Steps)", f"{forecast_steps}")
    fcol2.metric("Forecast Start", forecast_start.strftime('%Y-%m-%d') if hasattr(forecast_start, 'strftime') else str(forecast_start))
    fcol3.metric("Forecast End", forecast_end.strftime('%Y-%m-%d') if hasattr(forecast_end, 'strftime') else str(forecast_end))
    fcol4.metric("Current Price", f"${current_price:.2f}")

    st.divider()

    st.subheader("Projected Price Movement")
    pcol1, pcol2, pcol3, pcol4 = st.columns(4)
    pcol1.metric("Final Forecast", f"${forecast_final:.2f}")
    pcol2.metric("Absolute Change", f"{forecast_change:+.2f}", delta=f"{forecast_change_pct:+.2f}%")
    direction = "Bullish ↑" if forecast_change > 0 else ("Bearish ↓" if forecast_change < 0 else "Neutral →")
    pcol3.metric("Trend Direction", direction)

    if vol_col and vol_col in frame.columns:
        avg_volatility = frame[vol_col].mean()
        pcol4.metric("Avg Volatility (σ)", f"${avg_volatility:.2f}")
    else:
        pcol4.metric("Avg Volatility (σ)", "—")

    st.divider()

    # Display ES Context (Market Current)
    try:
        from core.volatility_models.es_data_fetcher import fetch_es_futures
        from core.data_pipeline import load_es_and_stock_aligned
        
        st.subheader("📊 MARKET CURRENT (ES Futures)")
        
        # Fetch ES context
        es_context = fetch_es_futures(days=30)
        
        if es_context and es_context.get('error') is None:
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric('ES Price', f'${es_context["es_price"]:.0f}' if es_context.get('es_price') else 'N/A')
            
            with col2:
                trend_arrow = '📈' if es_context.get('es_trend') == 'UP' else '📉' if es_context.get('es_trend') == 'DOWN' else '➡️'
                momentum_val = es_context.get('es_momentum', 0) * 100
                st.metric('ES Trend', trend_arrow, 
                          delta=f'{momentum_val:.2f}%' if momentum_val else None)
            
            with col3:
                volatility_val = es_context.get('es_volatility', 0) * 100
                st.metric('ES Volatility', f'{volatility_val:.1f}%' if volatility_val else 'N/A')
            
            # Try to get correlation from aligned data
            correlation = None
            try:
                aligned_data = load_es_and_stock_aligned(symbol, days=252)
                if aligned_data and aligned_data.get('correlation'):
                    correlation = aligned_data['correlation']
            except Exception:
                pass
            
            with col4:
                if correlation is not None:
                    st.metric('Stock-ES Correlation', f'{correlation:.2f}')
                    st.caption('0.6+ = Strong flow-through')
                else:
                    st.metric('Stock-ES Correlation', 'N/A')
            
            # Show stock vs ES comparison
            st.markdown("### 📈 Stock vs Market Current")
            if correlation is not None:
                st.info(f'''
                The market "current" (ES) is pushing {symbol}:
                - **ES moving:** {es_context.get('es_trend', 'UNKNOWN')} {momentum_val:.1f}%
                - **Correlation:** {correlation:.2f} (0=independent, 1=perfectly correlated)
                - **Implication:** {correlation*100:.0f}% of {symbol} moves expected from ES alone
                - **Alpha opportunity:** Trading the {100-correlation*100:.0f}% that's stock-specific
                ''')
            else:
                st.info(f'''
                ES Market Current:
                - **ES Trend:** {es_context.get('es_trend', 'UNKNOWN')} {momentum_val:.1f}%
                - **ES Volatility:** {volatility_val:.1f}%
                - **Note:** Stock-ES correlation not available. Enable ES-Conditional ARIMA-GARCH for correlation analysis.
                ''')
        else:
            st.warning("ES futures data not available. ES context display disabled.")
    except ImportError:
        st.info("ES futures integration not available. Install required dependencies.")
    except Exception as e:
        st.debug(f"ES context display error: {e}")
    
    st.divider()

    st.subheader("📈 Forecast with Confidence Bands")
    forecast_fig = safe_chart_creation(_plot_forecast, history, forecast, symbol, interval)
    st.plotly_chart(forecast_fig, use_container_width=True, key=f"forecast_chart_{symbol}_{interval}")

    st.divider()

    st.subheader("📊 Forecast Price Bands")
    bands_fig = safe_chart_creation(plot_garch_forecast_with_price_bands, forecast, current_price, symbol, interval)
    st.plotly_chart(bands_fig, use_container_width=True, key=f"forecast_price_bands_chart_{symbol}_{interval}")

    st.divider()

    if vol_col and vol_col in frame.columns:
        st.subheader("Volatility Profile Over Forecast Horizon")
        vol_fig = go.Figure()
        vol_fig.add_trace(go.Scatter(
            x=frame.index,
            y=frame[vol_col],
            mode="lines+markers",
            name="Conditional Volatility",
            line=dict(color="#ef4444", width=2),
            marker=dict(size=5),
        ))
        vol_fig.update_layout(
            xaxis_title="Date",
            yaxis_title="Volatility ($)",
            hovermode="x unified",
            height=360,
            margin=dict(l=0, r=0, t=40, b=0),
        )
        st.plotly_chart(vol_fig, use_container_width=True, key="volatility_profile_chart")

        vol_stats_col1, vol_stats_col2, vol_stats_col3, vol_stats_col4 = st.columns(4)
        vol_stats_col1.metric("Min Volatility", f"${frame[vol_col].min():.2f}")
        vol_stats_col2.metric("Max Volatility", f"${frame[vol_col].max():.2f}")
        vol_stats_col3.metric("Median Volatility", f"${frame[vol_col].median():.2f}")
        vol_stats_col4.metric("Volatility Std Dev", f"${frame[vol_col].std():.2f}")

        st.divider()

    try:
        xgboost_final = None
        trend_summary = generate_summary_report(
            current_price,
            forecast,
            xgboost_final=xgboost_final,
        )

        st.subheader("📊 Trend Analysis")
        display_forecast_summary(trend_summary)

        trend_fig = plot_trend_analysis(current_price, forecast, trend_summary)
        st.plotly_chart(trend_fig, use_container_width=True, key=f"trend_analysis_chart_{symbol}_{interval}")
    except Exception as exc:
        st.warning(f"Trend analysis unavailable: {exc}")

    st.divider()

    st.subheader("Forecast Summary Statistics")
    stats_data = {
        "Metric": [
            "Mean Forecast",
            "Median Forecast",
            "Min Forecast",
            "Max Forecast",
            "Forecast Range",
            "Forecast Std Dev",
        ],
        "Value": [
            f"${forecast_mean.mean():.2f}",
            f"${forecast_mean.median():.2f}",
            f"${forecast_mean.min():.2f}",
            f"${forecast_mean.max():.2f}",
            f"${forecast_mean.max() - forecast_mean.min():.2f}",
            f"${forecast_mean.std():.2f}",
        ]
    }
    stats_df = pd.DataFrame(stats_data)
    st.dataframe(stats_df, use_container_width=True, hide_index=True)

    st.divider()

    with st.expander("📋 View Forecast Data", expanded=False):
        display_frame = frame.reset_index()
        st.dataframe(display_frame, use_container_width=True)

        csv_data = display_frame.to_csv(index=False)
        st.download_button(
            label="💾 Download Forecast CSV",
            data=csv_data,
            file_name=f"{symbol}_forecast.csv",
            mime="text/csv",
        )


def _render_model_validation(predictions: Optional[pd.DataFrame], metrics: dict,
                             leakage_report: Optional[dict], split_warnings: list, symbol: str = "", interval: str = "") -> None:
    """
    Tab 5: Model Validation
    Purpose: Rigorous validation of predictions against actuals
    """
    st.header("✅ Model Validation")
    st.caption("Accuracy testing and residual analysis")

    st.subheader("📊 Error Metrics")
    ecol1, ecol2, ecol3, ecol4 = st.columns(4)
    mae_val = metrics.get('mae', float('nan'))
    rmse_val = metrics.get('rmse', float('nan'))
    mape_val = metrics.get('mape', float('nan'))
    r2_val = metrics.get('r2', float('nan'))

    ecol1.metric("MAE", f"${mae_val:.4f}" if np.isfinite(mae_val) else "—", help="Mean Absolute Error")
    ecol2.metric("RMSE", f"${rmse_val:.4f}" if np.isfinite(rmse_val) else "—", help="Root Mean Squared Error")
    ecol3.metric("MAPE", f"{mape_val * 100:.2f}%" if np.isfinite(mape_val) else "—", help="Mean Absolute Percentage Error")
    ecol4.metric("R²", f"{r2_val:.4f}" if np.isfinite(r2_val) else "—", help="Coefficient of Determination")

    st.divider()

    st.subheader("🔍 Data Quality & Leakage Checks")
    if leakage_report is not None:
        _render_leakage_report(leakage_report)
    else:
        st.info("No leakage report available")

    if split_warnings:
        st.warning("⚠️ **Split Warnings:**\n" + "\n".join(split_warnings))
    else:
        st.success("✅ No train/validation/test split warnings detected")

    st.divider()

    if predictions is None or predictions.empty:
        st.info("Residual analysis unavailable: predictions are missing.")
        return

    if 'target' not in predictions.columns or 'prediction' not in predictions.columns:
        st.warning("Predictions DataFrame missing required columns for residual analysis.")
        return

    frame = predictions.copy()
    actual = frame['target'].astype(float)
    predicted = frame['prediction'].astype(float)
    residuals = actual - predicted

    st.subheader("📉 Residual Analysis")

    rcol1, rcol2, rcol3, rcol4 = st.columns(4)
    rcol1.metric("Mean Residual", f"{residuals.mean():.4f}")
    rcol2.metric("Std Residual", f"{residuals.std():.4f}")
    rcol3.metric("Min Residual", f"{residuals.min():.4f}")
    rcol4.metric("Max Residual", f"{residuals.max():.4f}")

    st.divider()

    st.subheader("Residual vs Predicted Scatter")
    res_scatter_fig = go.Figure()
    res_scatter_fig.add_trace(go.Scatter(
        x=predicted,
        y=residuals,
        mode='markers',
        marker=dict(
            color=residuals.abs(),
            colorscale='Reds',
            showscale=True,
            colorbar=dict(title="|Residual|"),
            size=6,
            opacity=0.7,
        ),
        name='Residuals'
    ))
    res_scatter_fig.add_hline(y=0, line_dash="dash", line_color="#9ca3af", annotation_text="Zero Error")

    std_res = residuals.std()
    res_scatter_fig.add_hline(y=std_res, line_dash="dot", line_color="#ef4444", opacity=0.5)
    res_scatter_fig.add_hline(y=-std_res, line_dash="dot", line_color="#ef4444", opacity=0.5)

    res_scatter_fig.update_layout(
        xaxis_title="Predicted Values",
        yaxis_title="Residuals (Actual - Predicted)",
        hovermode='closest',
        height=450,
        margin=dict(l=0, r=0, t=40, b=0),
    )
    st.plotly_chart(res_scatter_fig, use_container_width=True, key=f"residual_scatter_chart_{symbol}_{interval}")

    st.divider()

    st.subheader("Residual Distribution")
    res_hist_fig = go.Figure()
    res_hist_fig.add_trace(go.Histogram(
        x=residuals,
        nbinsx=50,
        marker=dict(color='#6366f1', line=dict(color='white', width=1)),
        name='Residual Frequency',
        opacity=0.85,
    ))

    mean_res = residuals.mean()
    res_hist_fig.add_vline(x=0, line_dash="dash", line_color="#10b981", annotation_text="Zero", annotation_position="top")
    res_hist_fig.add_vline(x=mean_res, line_dash="dot", line_color="#f97316", annotation_text=f"Mean: {mean_res:.2f}", annotation_position="top right")

    res_hist_fig.update_layout(
        xaxis_title="Residual Value",
        yaxis_title="Frequency",
        height=400,
        margin=dict(l=0, r=0, t=40, b=0),
        showlegend=False,
    )
    st.plotly_chart(res_hist_fig, use_container_width=True, key=f"residual_histogram_chart_{symbol}_{interval}")

    st.divider()

    st.subheader("Q-Q Plot (Normality Check)")
    from scipy import stats
    theoretical_quantiles = stats.norm.ppf(np.linspace(0.01, 0.99, len(residuals)))
    sample_quantiles = np.sort(residuals)

    qq_fig = go.Figure()
    qq_fig.add_trace(go.Scatter(
        x=theoretical_quantiles,
        y=sample_quantiles,
        mode='markers',
        marker=dict(color='#8b5cf6', size=5, opacity=0.7),
        name='Residual Quantiles',
    ))

    diag_min = min(theoretical_quantiles.min(), sample_quantiles.min())
    diag_max = max(theoretical_quantiles.max(), sample_quantiles.max())
    qq_fig.add_trace(go.Scatter(
        x=[diag_min, diag_max],
        y=[diag_min, diag_max],
        mode='lines',
        line=dict(color='#ef4444', dash='dash'),
        name='Normal Distribution',
    ))

    qq_fig.update_layout(
        xaxis_title="Theoretical Quantiles",
        yaxis_title="Sample Quantiles",
        height=420,
        margin=dict(l=0, r=0, t=40, b=0),
    )
    st.plotly_chart(qq_fig, use_container_width=True, key=f"qq_plot_chart_{symbol}_{interval}")

    shapiro_stat, shapiro_p = stats.shapiro(residuals) if len(residuals) <= 5000 else (np.nan, np.nan)
    if np.isfinite(shapiro_p):
        if shapiro_p > 0.05:
            st.success(f"✅ Shapiro-Wilk test: p={shapiro_p:.4f} → Residuals appear normally distributed")
        else:
            st.warning(f"⚠️ Shapiro-Wilk test: p={shapiro_p:.4f} → Residuals may deviate from normality")
    else:
        st.info("Normality test skipped (sample too large or unavailable)")

    st.divider()

    with st.expander("📊 Detailed Residual Statistics", expanded=False):
        percentiles = [5, 10, 25, 50, 75, 90, 95]
        percentile_values = [np.percentile(residuals, p) for p in percentiles]
        percentile_data = pd.DataFrame({
            "Percentile": [f"{p}th" for p in percentiles],
            "Value": [f"{val:.4f}" for val in percentile_values],
        })
        st.dataframe(percentile_data, use_container_width=True, hide_index=True)

        st.caption(f"Skewness: {residuals.skew():.4f} | Kurtosis: {residuals.kurt():.4f}")


def _render_diagnostics(forecast_report: Optional[dict], forecast_enabled: bool) -> None:
    """
    Tab 7: Diagnostics
    Purpose: Advanced statistical diagnostics for model specification
    """
    st.header("⚙️ Diagnostics")
    st.caption("Advanced statistical diagnostics and model quality checks")

    if not forecast_enabled:
        st.info("Forecast diagnostics are only available when ARIMA-GARCH forecasting is enabled.")
        st.markdown("""
        ### 💡 Enable Diagnostics
        To view ARIMA-GARCH model diagnostics:
        1. Toggle **Enable ARIMA-GARCH forecast** in the sidebar
        2. Re-run the analysis
        3. Return to this tab for detailed model quality checks
        """)
        return

    if forecast_report is None:
        st.warning("No diagnostic information available for the current configuration.")
        st.info("Diagnostics are generated when ARIMA-GARCH forecasting is performed with optimization enabled.")
        return

    st.subheader("🔬 ARIMA-GARCH Optimization Report")
    _render_optimization_report(forecast_report)

    st.divider()

    st.subheader("Model Specification Summary")
    if isinstance(forecast_report, dict):
        spec_data = []
        if "arima_order" in forecast_report:
            spec_data.append({"Component": "ARIMA Order", "Value": str(forecast_report["arima_order"])})
        if "garch_order" in forecast_report:
            spec_data.append({"Component": "GARCH Order", "Value": str(forecast_report["garch_order"])})
        if "aic" in forecast_report:
            spec_data.append({"Component": "AIC", "Value": f"{forecast_report['aic']:.2f}"})
        if "bic" in forecast_report:
            spec_data.append({"Component": "BIC", "Value": f"{forecast_report['bic']:.2f}"})
        if "log_likelihood" in forecast_report:
            spec_data.append({"Component": "Log-Likelihood", "Value": f"{forecast_report['log_likelihood']:.2f}"})

        if spec_data:
            spec_df = pd.DataFrame(spec_data)
            st.dataframe(spec_df, use_container_width=True, hide_index=True)
        else:
            st.info("Detailed model specification not available in forecast report.")

    st.divider()

    st.subheader("Diagnostic Interpretation Guide")
    with st.expander("📖 Understanding Model Diagnostics", expanded=False):
        st.markdown("""
        **AIC (Akaike Information Criterion)**  
        - Lower values indicate better model fit with parsimony
        - Balances goodness-of-fit vs model complexity

        **BIC (Bayesian Information Criterion)**  
        - Similar to AIC but penalizes complexity more heavily
        - Useful for model selection among candidates

        **Log-Likelihood**  
        - Measures how well model explains observed data
        - Higher (less negative) is better

        **ARIMA Order (p, d, q)**  
        - `p`: Number of autoregressive terms
        - `d`: Degree of differencing
        - `q`: Number of moving average terms

        **GARCH Order (p, q)**  
        - `p`: GARCH lag terms (conditional variance)
        - `q`: ARCH lag terms (squared residuals)
        """)

    st.divider()

    with st.expander("🧪 Additional Diagnostic Checks", expanded=False):
        st.markdown("""
        ### Recommended Manual Checks
        - **Residual Autocorrelation**: Check Tab 5 for residual patterns
        - **Normality**: Review Q-Q plot in Model Validation tab
        - **Stationarity**: Ensure differencing order `d` stabilizes variance
        - **Volatility Clustering**: GARCH should capture heteroskedasticity

        ### Model Improvement Tips
        - If residuals show patterns → try higher ARIMA order
        - If volatility is unstable → adjust GARCH parameters
        - Compare AIC/BIC across multiple configurations
        """)


def main() -> None:
    # Page configuration
    st.set_page_config(
        page_title="📈 Stock Analysis Dashboard",
        page_icon="📈",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    
    # Initialize session state
    init_session_state()
    
    st.title("📈 Enhanced Stock Analysis Dashboard")
    st.caption("Real-time stock analysis with XGBoost ML predictions, ARIMA-GARCH forecasting, and technical indicators")

    uploaded_raw_frame: Optional[pd.DataFrame] = None
    uploaded_detected_interval: Optional[str] = None
    
    # Initialize tabs container (will be populated after analysis runs)
    tabs_container = None
    
    # Sidebar menu for module selection
    with st.sidebar:
        st.image("https://via.placeholder.com/200x80/2196f3/ffffff?text=Stock+Dashboard", use_container_width=True)  # Placeholder logo
        st.header("⚙️ Dashboard Controls")
        
        module = st.radio(
            "Choose Analysis Module",
            ["📊 Enhanced Dashboard", "🔮 ARIMA-GARCH Classifier"] if CLASSIFIER_AVAILABLE else ["📊 Enhanced Dashboard"],
            horizontal=False,
            label_visibility="collapsed"
        )
        st.divider()
    
    # Show ARIMA-GARCH Classifier if selected
    if CLASSIFIER_AVAILABLE and module == "ARIMA-GARCH Classifier":
        render_arima_garch_classifier()
        return
    
    # Original Pipeline Analysis
    if CLASSIFIER_AVAILABLE and module == "ARIMA-GARCH Classifier":
        # Classifier already rendered above, skip rest
        return

    with st.sidebar:
        st.header("Configuration")
        provider_mode = st.selectbox(
            "Data source", 
            ["Polygon.io API (Primary)", "Alpha Vantage API (Secondary)", "Yahoo Finance (Free Fallback)", "Auto (Smart Fallback)", "Synthetic sample", "Uploaded CSV"],
            help="NEW: Auto mode tries Polygon → Alpha Vantage → Yahoo Finance automatically! No API key needed for Yahoo."
        )
        
        # Map display name to internal name
        provider_map = {
            "Polygon.io API (Primary)": "Polygon API",
            "Alpha Vantage API (Secondary)": "Alpha Vantage API",
            "Yahoo Finance (Free Fallback)": "Yahoo Finance",
            "Auto (Smart Fallback)": "Auto",
            "Synthetic sample": "Synthetic sample",
            "Uploaded CSV": "Uploaded CSV"
        }
        provider_mode = provider_map.get(provider_mode, provider_mode)
        
        # Symbol selection with session state
        st.subheader("🎯 Symbol Selection")
        
        # Text input with callback
        symbol_default = "SYN" if provider_mode == "Synthetic sample" else st.session_state.active_symbol
        symbol = st.text_input(
            "Stock Symbol",
            value=symbol_default,
            key='symbol_input',
            on_change=update_symbol,
            help="Enter ticker symbol (e.g., AAPL, MSFT, GOOGL)"
        ).strip().upper()
        
        # Update active symbol if changed manually
        if symbol != st.session_state.active_symbol and provider_mode != "Synthetic sample":
            st.session_state.active_symbol = symbol
        
        # Watchlist management
        col_watch1, col_watch2, col_watch3 = st.columns([3, 1, 1])
        with col_watch1:
            if st.button("⭐ Add to Watchlist", use_container_width=True):
                add_to_watchlist()
        with col_watch2:
            if st.button("🔄", help="Refresh data"):
                manual_refresh()
        with col_watch3:
            if st.button("🗑️", help="Clear all cached data and results"):
                # Clear all session state caches
                st.session_state.data_cache = {}
                if 'pipeline' in st.session_state:
                    del st.session_state.pipeline
                if 'result' in st.session_state:
                    del st.session_state.result
                if 'last_params_hash' in st.session_state:
                    del st.session_state.last_params_hash
                if 'last_uploaded_file_id' in st.session_state:
                    del st.session_state.last_uploaded_file_id
                st.success("✓ All cached data cleared!")
                st.rerun()
        
        # Display watchlist
        if st.session_state.watchlist:
            with st.expander("📋 My Watchlist", expanded=False):
                for ws in st.session_state.watchlist:
                    col1, col2 = st.columns([4, 1])
                    with col1:
                        if st.button(f"📌 {ws}", key=f"watch_select_{ws}", use_container_width=True):
                            st.session_state.active_symbol = ws
                            st.rerun()
                    with col2:
                        if st.button("❌", key=f"watch_remove_{ws}", help=f"Remove {ws}"):
                            remove_from_watchlist(ws)
        
        st.divider()
        
        # Interval selection with standardized options
        st.subheader("⏱️ Time Interval")
        interval_options = PROVIDER_INTERVALS.get(provider_mode, STANDARD_INTERVALS['all'])
        
        # Determine default index based on provider
        if provider_mode in ["Polygon API", "Alpha Vantage API", "Yahoo Finance", "Auto"]:
            default_index = interval_options.index('1d') if '1d' in interval_options else len(interval_options) - 1
        elif provider_mode == "Synthetic sample":
            default_index = interval_options.index('30min') if '30min' in interval_options else 0
        else:
            default_index = interval_options.index('1d') if '1d' in interval_options else 0
        
        interval = st.selectbox(
            "Data Interval",
            options=interval_options,
            index=default_index,
            key=f"{provider_mode.lower().replace(' ', '_')}_interval",
            help=f"Available intervals for {provider_mode}"
        )
        
        # Show provider-specific guidance
        if provider_mode == "Polygon API":
            st.caption("📊 Polygon.io: Intraday (1min-60min) or Daily (1d) - 2 years history")
        elif provider_mode == "Alpha Vantage API":
            st.caption("📊 Alpha Vantage: Intraday (1min-60min) or Daily (1d) - 20+ years for daily")
        elif provider_mode == "Yahoo Finance":
            st.caption("🎉 Yahoo Finance: All intervals including Weekly (1wk) and Monthly (1mo)")
        elif provider_mode == "Auto":
            st.caption("🔄 Auto mode: Uses best available interval from active provider")
        
        st.divider()
        
        # Date range selection
        st.subheader("📅 Date Range")
        
        col_date1, col_date2 = st.columns(2)
        
        today = date.today()
        
        # Smart default dates based on interval
        if interval in ['1min', '5min', '15min']:
            default_start = today - timedelta(days=7)  # 1 week for minute data
            max_range_days = 30  # API limits for intraday
        elif interval in ['30min', '60min']:
            default_start = today - timedelta(days=30)  # 1 month for hourly
            max_range_days = 90
        elif interval == '4h':
            default_start = today - timedelta(days=90)  # 3 months for 4-hour data
            max_range_days = 180  # 6 months max
        else:  # Daily, weekly, monthly
            default_start = today - timedelta(days=365)  # 1 year for daily+
            max_range_days = 730 if provider_mode != "Polygon API" else 730  # 2 years
        
        with col_date1:
            start_date = st.date_input(
                "Start Date",
                value=default_start,
                max_value=today,
                help=f"Data will be fetched from this date (max {max_range_days} days back for {interval})"
            )
        
        with col_date2:
            end_date = st.date_input(
                "End Date",
                value=today,
                min_value=start_date,
                max_value=today,
                help="Data will be fetched up to this date (today or earlier)"
            )
        
        # Validate date range
        days_requested = (end_date - start_date).days
        if days_requested > max_range_days:
            st.warning(f"⚠️ Requested range ({days_requested} days) exceeds recommended maximum ({max_range_days} days) for {interval} interval. API may return limited data.")
        elif days_requested < 1:
            st.error("❌ End date must be after start date")
        
        # Show actual date range that will be requested
        st.caption(f"📊 Requesting data: {start_date} to {end_date} ({days_requested} days)")
    
    # Show API provider status
    if provider_mode in ["Polygon API", "Alpha Vantage API", "Yahoo Finance", "Auto"]:
        from src.option_analysis.config import DataProviderConfig
        
        with st.expander("📊 Provider Status", expanded=False):
            status = DataProviderConfig.get_status()
            
            # Polygon.io (Primary)
            if status['polygon_configured']:
                st.success(f"✓ Polygon.io (Primary): {status['rate_limits']['polygon']}")
            else:
                st.warning("⚠️ Polygon.io: Not configured")
            
            # Alpha Vantage (Secondary)
            if status['alpha_vantage_configured']:
                st.success(f"✓ Alpha Vantage (Secondary): {status['rate_limits']['alpha_vantage']}")
            else:
                st.warning("⚠️ Alpha Vantage: Not configured")
            
            # Yahoo Finance (Always available!)
            st.success(f"✓ Yahoo Finance (Free): {status['rate_limits']['yahoo_finance']} 🎉")
            
            if provider_mode == "Auto":
                st.info(f"🔄 Auto mode: polygon → alpha_vantage → yahoo_finance")
    
    # Initialize visualization defaults
    use_enhanced_chart = True
    show_volume = True
    show_rsi = True
    show_macd = True
    show_performance_metrics = False
    
    # Visualization Options (can override defaults)
    with st.expander("📊 Chart & Visualization Options", expanded=False):
        viz_col1, viz_col2 = st.columns(2)
        
        with viz_col1:
            use_enhanced_chart = st.checkbox(
                "📈 Enhanced Multi-Panel Charts",
                value=True,
                help="Show candlestick chart with volume, RSI, and MACD indicators"
            )
            
            if use_enhanced_chart:
                show_volume = st.checkbox("📊 Show Volume", value=True)
                show_rsi = st.checkbox("📉 Show RSI Indicator", value=True)
                show_macd = st.checkbox("📈 Show MACD Indicator", value=True)
        
        with viz_col2:
            show_performance_metrics = st.checkbox(
                "📊 Performance Metrics Dashboard",
                value=False,
                help="Display Sharpe ratio, drawdown analysis, and return statistics"
            )
    
    # Provider-specific configurations
    if provider_mode == "Uploaded CSV":
        st.divider()
        st.subheader("📁 CSV Upload")
        
        # Use session state to track uploaded file and clear previous results
        uploaded_file = st.file_uploader(
            "Upload CSV File", 
            type="csv",
            key="csv_uploader",
            help="Upload a new CSV to clear previous analysis and start fresh"
        )
        
        # Track if file changed to clear results
        if uploaded_file is not None:
            # Generate unique identifier for file
            file_id = f"{uploaded_file.name}_{uploaded_file.size}"
            
            # Check if this is a new file (different from last upload)
            if 'last_uploaded_file_id' not in st.session_state or st.session_state.last_uploaded_file_id != file_id:
                st.session_state.last_uploaded_file_id = file_id
                # Clear previous results when new file is uploaded
                if 'pipeline' in st.session_state:
                    del st.session_state.pipeline
                if 'result' in st.session_state:
                    del st.session_state.result
                st.info("🆕 New CSV detected - previous results cleared")
            
            try:
                uploaded_raw_frame = _prepare_uploaded_frame(uploaded_file)
            except Exception as exc:
                st.error(f"Failed to parse CSV: {exc}")
                st.stop()
                
            # Show CSV info
            available_start = uploaded_raw_frame["timestamp"].min().date()
            available_end = uploaded_raw_frame["timestamp"].max().date()
            uploaded_detected_interval = _detect_interval(uploaded_raw_frame)
            
            st.success(f"✅ Loaded {len(uploaded_raw_frame):,} rows")
            st.caption(f"📅 Date range: {available_start} to {available_end}")
            st.caption(f"⏱️ Detected interval: {uploaded_detected_interval}")
            
            # Override interval if detected
            if uploaded_detected_interval in interval_options:
                interval = uploaded_detected_interval
                st.info(f"Using detected interval: {uploaded_detected_interval}")
        else:
            # No file uploaded - clear tracking
            if 'last_uploaded_file_id' in st.session_state:
                del st.session_state.last_uploaded_file_id
            st.warning("⚠️ Please upload a CSV file to continue")
    
    # Analysis Settings (outside CSV conditional so always available)
    st.divider()
    st.subheader("⚙️ Analysis Settings")
    
    # Forecast settings
    forecast_enabled = st.toggle("Enable ARIMA-GARCH forecast", value=True)
    forecast_horizon = st.slider("Forecast horizon", min_value=5, max_value=60, value=20, step=5)
    
    # Auto-set forecast strategy based on data source
    if provider_mode in ["Alpha Vantage API", "Polygon API", "Auto"]:
        forecast_strategy = "Fixed (ARIMA(1,0,1)-GARCH(1,1))"
        st.info("📊 Using fixed ARIMA(1,0,1)-GARCH(1,1) strategy for API data")
    else:
        forecast_strategy = st.selectbox(
            "Forecast strategy",
            options=["Automated optimizer", "Fixed (ARIMA(1,0,1)-GARCH(1,1))"],
            index=0,
            help="Optimizer runs model selection, fixed uses the classic ARIMA(1,0,1)+GARCH(1,1).",
        )
    
    # Auto-set trainer based on data source
    if provider_mode in ["Alpha Vantage API", "Polygon API", "Auto"]:
        trainer_mode = "XGBoost"
        st.info("🤖 Using XGBoost trainer for API data")
    else:
        trainer_mode = st.selectbox("Trainer", options=["Baseline mean", "XGBoost"], index=0)

    # API key inputs
    api_key_input: Optional[str] = None
    polygon_key_input: Optional[str] = None
    
    if provider_mode == "Alpha Vantage API" or provider_mode == "Auto":
        secret_key = _load_secret_api_key()
        env_key = os.getenv("ALPHA_VANTAGE_API_KEY", "") or secret_key
        api_key_input = st.text_input(
            "Alpha Vantage API key",
            value=env_key,
            type="password",
            help="Stored locally for this session only."
        ).strip() or None
    
    if provider_mode == "Polygon API" or provider_mode == "Auto":
        from src.option_analysis.config import DataProviderConfig
        polygon_env = os.getenv("POLYGON_API_KEY", "") or DataProviderConfig.POLYGON_KEY
        polygon_key_input = st.text_input(
            "Polygon.io API key",
            value=polygon_env,
            type="password",
            help="Stored locally for this session only. Get free key at polygon.io"
        ).strip() or None
    
    # Initialize uploaded_raw_frame if not already set
    if 'uploaded_raw_frame' not in locals():
        uploaded_raw_frame = None
    
    run_disabled = provider_mode == "Uploaded CSV" and uploaded_raw_frame is None
    run_button = st.button("Run analysis", type="primary", disabled=run_disabled)

    if not run_button:
        st.info("Adjust parameters and click 'Run analysis' to execute the pipeline.")
        return
    
    # Create Tab Structure - moved to appear right after header when analysis runs
    st.divider()
    tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
        "📊 Data Overview",
        "📈 Technical Analysis", 
        "🤖 ML Predictions",
        "🔮 ARIMA-GARCH Forecast",
        "✅ Model Validation",
        "🎯 Performance Metrics",
        "⚙️ Diagnostics"
    ])
    
    # Generate parameter hash to detect configuration changes
    import hashlib
    param_string = f"{symbol}|{provider_mode}|{interval}|{start_date}|{end_date}|{trainer_mode}|{forecast_enabled}|{forecast_horizon}|{forecast_strategy}"
    current_params_hash = hashlib.md5(param_string.encode()).hexdigest()
    
    # Check if parameters changed since last run
    if 'last_params_hash' in st.session_state and st.session_state.last_params_hash != current_params_hash:
        # Parameters changed - clear cached data
        st.session_state.data_cache = {}
        if 'pipeline' in st.session_state:
            del st.session_state.pipeline
        if 'result' in st.session_state:
            del st.session_state.result
        st.info("🔄 Configuration changed - clearing previous results and fetching fresh data...")
    
    # Store current parameter hash
    st.session_state.last_params_hash = current_params_hash

    # Show what we're analyzing
    st.divider()
    st.subheader("🔍 Analysis Configuration")
    
    config_col1, config_col2, config_col3, config_col4 = st.columns(4)
    with config_col1:
        st.metric("Symbol", symbol)
        st.caption(f"Provider: {provider_mode}")
    with config_col2:
        st.metric("Date Range", f"{(end_date - start_date).days} days")
        st.caption(f"{start_date} to {end_date}")
    with config_col3:
        st.metric("Interval", interval)
        st.caption(f"Forecast: {'Enabled' if forecast_enabled else 'Disabled'}")
    with config_col4:
        st.metric("Model", trainer_mode)
        st.caption(f"Horizon: {forecast_horizon if forecast_enabled else 'N/A'}")

    try:
        start_dt, end_dt = _datetimes_from_inputs(start_date, end_date)
    except ValueError as exc:
        st.error(str(exc))
        return

    uploaded_frame: Optional[pd.DataFrame] = None
    if provider_mode == "Uploaded CSV" and uploaded_raw_frame is not None:
        uploaded_frame, interval_override = ensure_daily_for_garch(
            uploaded_raw_frame,
            forecast_enabled=forecast_enabled,
            symbol=symbol or None,
        )
        interval = interval_override

    try:
        pipeline, fetcher = _build_pipeline(
            provider_mode=provider_mode,
            interval=interval,
            trainer_mode=trainer_mode,
            forecast_enabled=forecast_enabled,
            forecast_horizon=forecast_horizon,
            forecast_strategy=forecast_strategy,
            api_key=api_key_input,
            polygon_key=polygon_key_input,
            uploaded_frame=uploaded_frame,
        )
    except Exception as exc:
        st.error(f"Failed to initialise pipeline: {exc}")
        return

    with st.spinner("Fetching data and running pipeline..."):
        try:
            history = fetcher.fetch(symbol, start_dt, end_dt, interval)
            result = pipeline.run(symbol=symbol, start=start_dt, end=end_dt, interval=interval)
        except Exception as exc:
            st.error(f"Pipeline execution failed: {exc}")
            import traceback
            with st.expander("View error details"):
                st.code(traceback.format_exc())
            return
    
    # Extract results from pipeline
    metrics = result.get("metrics", {})
    leakage_report = result.get("leakage_report")
    split_warnings = result.get("split_warnings", [])
    predictions = result.get("predictions")
    forecast = result.get("forecast")
    forecast_report = result.get("forecast_report")
    feature_importance = result.get("feature_importance")
    
    # Calculate R² if not already present
    if 'r2' not in metrics and predictions is not None and not predictions.empty:
        if 'target' in predictions.columns and 'prediction' in predictions.columns:
            from sklearn.metrics import r2_score
            try:
                metrics['r2'] = r2_score(predictions['target'], predictions['prediction'])
            except Exception:
                pass
    
    # Render Tab Content - moved to appear right after pipeline execution
    # Tab 1: Data Overview
    with tab1:
        _render_data_overview(history, symbol, interval, start_date, end_date)
    
    # Tab 2: Technical Analysis
    with tab2:
        _render_technical_analysis(history, use_enhanced_chart, show_volume, show_rsi, show_macd, forecast, symbol, interval)
    
    # Tab 3: ML Predictions
    with tab3:
        _render_ml_predictions(predictions, metrics, feature_importance, trainer_mode, symbol, interval)
    
    # Tab 4: ARIMA-GARCH Forecast
    with tab4:
        _render_arima_garch_forecast(history, forecast, forecast_report, symbol, interval)
    
    # Tab 5: Model Validation
    with tab5:
        _render_model_validation(predictions, metrics, leakage_report, split_warnings, symbol, interval)
    
    # Tab 6: Performance Metrics
    with tab6:
        if show_performance_metrics:
            render_performance_metrics(history)
        else:
            st.info("💡 Enable 'Performance Metrics Dashboard' in the visualization options to see investment performance analysis.")
            if st.button("Enable Performance Metrics"):
                st.rerun()
    
    # Tab 7: Diagnostics
    with tab7:
        _render_diagnostics(forecast_report, forecast_enabled)
    
    # Data Fetch Summary (moved below tabs)
    st.divider()
    st.subheader("📊 Data Fetch Summary")
    
    actual_start = history['timestamp'].min()
    actual_end = history['timestamp'].max()
    actual_bars = len(history)
    
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric("Symbol", symbol)
    with col2:
        matches_start = (actual_start.date() == start_date)
        delta_label = "✓ Match" if matches_start else f"Δ {(actual_start.date() - start_date).days}d"
        st.metric("Start Date", actual_start.strftime('%Y-%m-%d'), 
                 delta=delta_label,
                 delta_color="normal" if matches_start else "off")
        st.caption(f"Requested: {start_date}")
    with col3:
        matches_end = (actual_end.date() == end_date)
        delta_label = "✓ Match" if matches_end else f"Δ {(actual_end.date() - end_date).days}d"
        st.metric("End Date", actual_end.strftime('%Y-%m-%d'),
                 delta=delta_label,
                 delta_color="normal" if matches_end else "off")
        st.caption(f"Requested: {end_date}")
    with col4:
        st.metric("Interval", interval)
        st.caption(f"Provider: {provider_mode}")
    with col5:
        span_days = (actual_end - actual_start).days
        st.metric("Bars Received", f"{actual_bars:,}")
        st.caption(f"Span: {span_days} days")
    
    # Show warning if data doesn't match request
    if not matches_start or not matches_end:
        st.warning(
            f"⚠️ **Data Range Mismatch**: "
            f"Requested {start_date} to {end_date}, "
            f"but received {actual_start.date()} to {actual_end.date()}. "
            f"This may be due to API limitations, weekends/holidays, or data availability."
        )
    
    
    st.caption("� Tip: Use Streamlit's rerun capability to iterate on configurations quickly.")


if __name__ == "__main__":
    main()

