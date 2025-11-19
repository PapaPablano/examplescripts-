#!/usr/bin/env python3
"""
SuperTrend AI Charting Module
Adapts your verified SuperTrend AI implementation for dashboard/charting use
"""

import pandas as pd
import numpy as np
import sys
from pathlib import Path

# Import your existing SuperTrend AI implementation
# Adjust path to match your project structure
sys.path.insert(0, str(Path(__file__).parent.parent))
from src.option_analysis.supertrend_ai import SuperTrendAI


def calculate_supertrend_ai(df, atr_length=10, min_mult=1.0, max_mult=5.0, 
                           step=0.5, perf_alpha=10.0, from_cluster='Best'):
    """
    Calculate SuperTrend AI indicator values for charting
    
    Parameters:
    -----------
    df : pandas.DataFrame
        OHLC data with columns: open, high, low, close
    atr_length : int
        ATR period (default: 10)
    min_mult : float
        Minimum factor (default: 1.0)
    max_mult : float
        Maximum factor (default: 5.0)
    step : float
        Factor step size (default: 0.5)
    perf_alpha : float
        Performance smoothing factor (default: 10.0)
    from_cluster : str
        Cluster selection: 'Best', 'Average', 'Worst' (default: 'Best')
    
    Returns:
    --------
    tuple
        (result_df, info_dict) where:
        - result_df has columns: supertrend, trend, target_factor, perf_ama, perf_index
        - info_dict contains clustering metadata
    """
    
    # Initialize SuperTrend AI with your data
    st_ai = SuperTrendAI(
        df=df,
        atr_length=atr_length,
        min_mult=min_mult,
        max_mult=max_mult,
        step=step,
        perf_alpha=perf_alpha,
        from_cluster=from_cluster
    )
    
    # Calculate indicators
    result_df, info = st_ai.calculate()
    
    return result_df, info


def plot_supertrend_ai(df, result_df, info=None):
    """
    Create interactive chart with SuperTrend AI overlay and cluster diagnostics
    
    Parameters:
    -----------
    df : pandas.DataFrame
        Original OHLC data
    result_df : pandas.DataFrame
        SuperTrend AI calculation results
    info : dict, optional
        SuperTrend AI info dictionary with cluster diagnostics
    """
    try:
        import plotly.graph_objects as go
        from plotly.subplots import make_subplots
    except ImportError:
        print("Warning: plotly not installed. Install with: pip install plotly")
        return
    
    # Determine number of rows based on available data
    num_rows = 1
    row_heights = [0.6]
    subplot_titles = ['Price & SuperTrend AI']
    
    # Add performance index subplot if available
    if 'perf_ama' in result_df.columns:
        num_rows += 1
        row_heights.append(0.2)
        subplot_titles.append('Performance Index')
    
    # Add cluster diagnostics if available
    if info and 'cluster_diagnostics' in info:
        num_rows += 1
        row_heights.append(0.2)
        subplot_titles.append('Cluster Analysis')
    
    # Normalize row heights
    total_height = sum(row_heights)
    row_heights = [h / total_height for h in row_heights]
    
    # Create subplots
    if num_rows == 1:
        fig = go.Figure()
    else:
        fig = make_subplots(
            rows=num_rows, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.03,
            row_heights=row_heights,
            subplot_titles=subplot_titles
        )
    
    current_row = 1
    
    # Candlestick chart
    candlestick = go.Candlestick(
        x=result_df.index,
        open=result_df['open'],
        high=result_df['high'],
        low=result_df['low'],
        close=result_df['close'],
        name='Price',
        increasing_line_color='#26a69a',
        decreasing_line_color='#ef5350'
    )
    
    if num_rows == 1:
        fig.add_trace(candlestick)
    else:
        fig.add_trace(candlestick, row=current_row, col=1)
    
    # SuperTrend AI with dynamic coloring
    if 'supertrend' in result_df.columns and 'trend' in result_df.columns:
        # Create segments for dynamic coloring based on trend
        trend_changes = result_df['trend'].diff().fillna(0) != 0
        segment_starts = result_df.index[trend_changes].tolist() + [len(result_df)]
        
        for i in range(len(segment_starts) - 1):
            start_idx = segment_starts[i]
            end_idx = segment_starts[i + 1]
            segment_df = result_df.iloc[start_idx:end_idx]
            
            # Determine color based on trend
            trend_value = segment_df['trend'].iloc[0]
            color = '#10b981' if trend_value == 1 else '#ef4444'
            
            # Create segment
            supertrend_segment = go.Scatter(
                x=segment_df.index,
                y=segment_df['supertrend'],
                name='SuperTrend AI' if i == 0 else None,
                line=dict(color=color, width=2),
                mode='lines',
                hovertemplate='SuperTrend: $%{y:.2f}<br>Trend: %{customdata}<extra></extra>',
                customdata=[('Bullish' if trend_value == 1 else 'Bearish')] * len(segment_df),
                showlegend=False if i > 0 else True
            )
            
            if num_rows == 1:
                fig.add_trace(supertrend_segment)
            else:
                fig.add_trace(supertrend_segment, row=current_row, col=1)
        
        # Add upper/lower bands with fill
        if 'upper_band' in result_df.columns and 'lower_band' in result_df.columns:
            # Upper band
            upper_band = go.Scatter(
                x=result_df.index,
                y=result_df['upper_band'],
                name='ST Upper',
                line=dict(color='rgba(16, 185, 129, 0.6)', width=1, dash='dot'),
                mode='lines',
                showlegend=False,
                hovertemplate='ST Upper: $%{y:.2f}<extra></extra>'
            )
            
            # Lower band
            lower_band = go.Scatter(
                x=result_df.index,
                y=result_df['lower_band'],
                name='ST Lower',
                line=dict(color='rgba(239, 68, 68, 0.6)', width=1, dash='dot'),
                fill='tonexty',
                fillcolor='rgba(0, 188, 212, 0.1)',
                showlegend=False,
                hovertemplate='ST Lower: $%{y:.2f}<extra></extra>'
            )
            
            if num_rows == 1:
                fig.add_trace(upper_band)
                fig.add_trace(lower_band)
            else:
                fig.add_trace(upper_band, row=current_row, col=1)
                fig.add_trace(lower_band, row=current_row, col=1)
        
        # Add adaptive MA if available
        if 'perf_ama' in result_df.columns:
            perf_ama = go.Scatter(
                x=result_df.index,
                y=result_df['perf_ama'],
                name='Adaptive MA',
                line=dict(color='purple', width=1.5, dash='dash'),
                mode='lines',
                hovertemplate='Adaptive MA: $%{y:.2f}<extra></extra>'
            )
            
            if num_rows == 1:
                fig.add_trace(perf_ama)
            else:
                fig.add_trace(perf_ama, row=current_row, col=1)
    
    # Add signal flags with performance metrics
    if 'signal' in result_df.columns:
        signals = result_df[result_df['signal'] != 0]
        if len(signals) > 0:
            # Buy signals (green flags)
            buy_signals = signals[signals['signal'] == 1]
            if len(buy_signals) > 0:
                buy_flags = go.Scatter(
                    x=buy_signals.index,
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
                    hovertemplate='Buy Signal %{text}<br>Price: $%{y:.2f}<br>ST Level: $%{customdata:.2f}<extra></extra>',
                    customdata=buy_signals['supertrend']
                )
                
                if num_rows == 1:
                    fig.add_trace(buy_flags)
                else:
                    fig.add_trace(buy_flags, row=current_row, col=1)
            
            # Sell signals (red flags)
            sell_signals = signals[signals['signal'] == -1]
            if len(sell_signals) > 0:
                sell_flags = go.Scatter(
                    x=sell_signals.index,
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
                    hovertemplate='Sell Signal %{text}<br>Price: $%{y:.2f}<br>ST Level: $%{customdata:.2f}<extra></extra>',
                    customdata=sell_signals['supertrend']
                )
                
                if num_rows == 1:
                    fig.add_trace(sell_flags)
                else:
                    fig.add_trace(sell_flags, row=current_row, col=1)
    
    # Add performance index subplot
    if 'perf_ama' in result_df.columns and num_rows > 1:
        current_row += 1
        perf_trace = go.Scatter(
            x=result_df.index,
            y=result_df['perf_ama'],
            name='Performance Index',
            line=dict(color='purple', width=2),
            mode='lines',
            hovertemplate='Perf Index: %{y:.4f}<extra></extra>'
        )
        fig.add_trace(perf_trace, row=current_row, col=1)
    
    # Add cluster diagnostics subplot
    if info and 'cluster_diagnostics' in info and num_rows > 2:
        current_row += 1
        # Create cluster performance bar chart
        cluster_names = list(info['cluster_diagnostics'].keys())
        cluster_sizes = [info['cluster_diagnostics'][name]['size'] for name in cluster_names]
        cluster_perfs = [info['cluster_diagnostics'][name]['avg_performance'] for name in cluster_names]
        
        cluster_trace = go.Bar(
            x=cluster_names,
            y=cluster_perfs,
            name='Cluster Performance',
            marker_color=['green', 'orange', 'red'],
            hovertemplate='%{x}: %{y:.4f}<extra></extra>'
        )
        fig.add_trace(cluster_trace, row=current_row, col=1)
    
    # Update layout
    fig.update_layout(
        title='SuperTrend AI Indicator with Cluster Analysis',
        xaxis_rangeslider_visible=False,
        height=800,
        showlegend=True
    )
    
    fig.show()


def create_cluster_analysis_table(info):
    """
    Create cluster analysis table for dashboard display
    
    Parameters:
    -----------
    info : dict
        SuperTrend AI info dictionary with cluster diagnostics
    
    Returns:
    --------
    pandas.DataFrame
        Formatted cluster analysis table
    """
    if not info or 'cluster_diagnostics' not in info:
        return pd.DataFrame()
    
    cluster_data = []
    for cluster_name, diagnostics in info['cluster_diagnostics'].items():
        cluster_data.append({
            'Cluster': cluster_name,
            'Size': diagnostics['size'],
            'Dispersion': f"{diagnostics['dispersion']:.4f}",
            'Avg Performance': f"{diagnostics['avg_performance']:.4f}",
            'Factors': ', '.join([f"{f:.1f}" for f in diagnostics['factors']])
        })
    
    return pd.DataFrame(cluster_data)


def export_for_dashboard(result_df, output_path='supertrend_ai_data.csv'):
    """
    Export SuperTrend AI values for dashboard integration
    
    Parameters:
    -----------
    result_df : pandas.DataFrame
        SuperTrend AI calculation results
    output_path : str
        Output CSV file path
    """
    
    # Select key columns for dashboard
    dashboard_cols = [
        'open', 'high', 'low', 'close',  # OHLC data
        'supertrend',
        'trend',
        'target_factor',
        'perf_ama',
    ]
    
    # Add perf_index if available
    if 'perf_index' in result_df.columns:
        dashboard_cols.append('perf_index')
    
    # Select only columns that exist
    available_cols = [col for col in dashboard_cols if col in result_df.columns]
    export_df = result_df[available_cols].copy()
    
    export_df.to_csv(output_path, index=True)
    print(f"✅ Dashboard data exported to: {output_path}")
    
    return export_df


# Example usage
if __name__ == "__main__":
    # Try to load CRWD data if available
    crwd_file = Path(__file__).parent.parent / 'CRWD_4h_2024-07-25_2025-10-24.csv'
    
    if crwd_file.exists():
        df = pd.read_csv(crwd_file)
        print(f"Loaded {len(df)} rows from {crwd_file}")
        
        # Ensure we have required columns
        required_cols = ['open', 'high', 'low', 'close']
        if all(col in df.columns for col in required_cols):
            # Calculate SuperTrend AI
            result_df, info = calculate_supertrend_ai(df)
            
            # Display summary
            print("\n" + "="*60)
            print("SuperTrend AI Calculation Complete")
            print("="*60)
            print(f"Data points: {len(result_df)}")
            print(f"Current trend: {'Bullish' if result_df['trend'].iloc[-1] == 1 else 'Bearish'}")
            print(f"Current SuperTrend level: ${result_df['supertrend'].iloc[-1]:.2f}")
            print(f"Optimal factor: {result_df['target_factor'].iloc[-1]:.2f}")
            if 'perf_index' in result_df.columns:
                print(f"Performance index: {result_df['perf_index'].iloc[-1]:.4f}")
            
            # Export for dashboard
            export_for_dashboard(result_df)
            
            # Create interactive chart
            try:
                plot_supertrend_ai(df, result_df)
            except Exception as e:
                print(f"Note: Could not display plot: {e}")
        else:
            print(f"Error: Missing required columns. Found: {df.columns.tolist()}")
    else:
        print(f"Note: CRWD data file not found at {crwd_file}")
        print("Run this script with a CSV file that has OHLC columns.")
