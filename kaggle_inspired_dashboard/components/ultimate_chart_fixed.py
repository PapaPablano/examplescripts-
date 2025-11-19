"""Fixed Ultimate Chart with datetime comparison bug resolved"""

import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
from typing import Dict, Optional
from datetime import timedelta

def create_ultimate_chart(
     pd.DataFrame,
    symbol: str,
    direct_predictions: Optional[Dict[int, float]] = None,
    prophet_forecast: Optional[pd.DataFrame] = None,
    stl_components: Optional[Dict[str, pd.Series]] = None,
    show_volume: bool = True,
    show_technical: bool = True
) -> go.Figure:
    """Create comprehensive interactive chart - FIXED VERSION"""
    
    # Subplot layout
    if show_volume:
        rows = 2
        row_heights = [0.7, 0.3]
        specs = [[{"secondary_y": True}], [{}]]
    else:
        rows = 1
        row_heights = [1.0]
        specs = [[{"secondary_y": True}]]
    
    fig = make_subplots(
        rows=rows, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=row_heights,
        specs=specs
    )
    
    # LAYER 1: OHLC
    fig.add_trace(go.Candlestick(
        x=data.index,
        open=data['open'],
        high=data['high'],
        low=data['low'],
        close=data['close'],
        name='OHLC',
        increasing_line_color='#26a69a',
        decreasing_line_color='#ef5350'
    ), row=1, col=1)
    
    # LAYER 2: STL Trend  
    if stl_components and 'trend' in stl_components:
        trend = stl_components['trend']
        if not trend.isna().all():  # Only if trend has values
            fig.add_trace(go.Scatter(
                x=trend.index,
                y=trend.values,
                mode='lines',
                name='STL Trend',
                line=dict(color='#FFA726', width=3, dash='dash'),
                visible='legendonly'
            ), row=1, col=1)
    
    # LAYER 3: Technical Indicators
    if show_technical:
        sma_20 = data['close'].rolling(20).mean()
        sma_50 = data['close'].rolling(50).mean()
        
        fig.add_trace(go.Scatter(
            x=data.index, y=sma_20,
            mode='lines', name='SMA(20)',
            line=dict(color='#42A5F5', width=1.5),
            visible='legendonly'
        ), row=1, col=1)
        
        fig.add_trace(go.Scatter(
            x=data.index, y=sma_50,
            mode='lines', name='SMA(50)',
            line=dict(color='#AB47BC', width=1.5),
            visible='legendonly'
        ), row=1, col=1)
    
    # LAYER 4: Direct Predictions
    if direct_predictions:
        last_date = data.index[-1]
        current_price = data['close'].iloc[-1]
        
        pred_dates = [last_date]
        pred_prices = [current_price]
        
        for horizon in sorted(direct_predictions.keys()):
            pred_dates.append(last_date + timedelta(days=horizon))
            pred_prices.append(direct_predictions[horizon])
        
        fig.add_trace(go.Scatter(
            x=pred_dates, y=pred_prices,
            mode='lines+markers',
            name='Direct Forecast',
            line=dict(color='#2196F3', width=4),
            marker=dict(size=10, color='#2196F3', symbol='diamond')
        ), row=1, col=1)
    
    # LAYER 5: Prophet Forecast - FIXED!
    if prophet_forecast is not None and len(prophet_forecast) > 0:
        try:
            # Convert both to timezone-naive datetime for comparison
            last_date = pd.Timestamp(data.index[-1])
            
            # Remove timezone if present
            if hasattr(last_date, 'tz') and last_date.tz is not None:
                last_date = last_date.tz_localize(None)
            
            # Convert Prophet ds column
            prophet_ds = pd.to_datetime(prophet_forecast['ds'])
            if prophet_ds.dt.tz is not None:
                prophet_ds = prophet_ds.dt.tz_localize(None)
            
            # Now comparison will work!
            future_mask = prophet_ds > last_date
            future = prophet_forecast[future_mask]
            
            if len(future) > 0:
                fig.add_trace(go.Scatter(
                    x=future['ds'], y=future['yhat'],
                    mode='lines', name='Prophet Forecast',
                    line=dict(color='#9C27B0', width=3, dash='dot'),
                    visible='legendonly'
                ), row=1, col=1)
        except Exception as e:
            print(f"⚠️  Could not add Prophet forecast: {e}")
    
    # LAYER 6: Volume
    if show_volume:
        colors = ['#26a69a' if data['close'].iloc[i] >= data['open'].iloc[i] 
                  else '#ef5350' for i in range(len(data))]
        fig.add_trace(go.Bar(
            x=data.index, y=data['volume'],
            name='Volume', marker_color=colors
        ), row=2, col=1)
    
    # Layout
    fig.update_layout(
        title=f"<b>{symbol}</b> - Ultimate Analysis",
        template='plotly_dark',
        hovermode='x unified',
        height=900 if show_volume else 700,
        xaxis=dict(
            rangeslider=dict(visible=False),
            rangeselector=dict(buttons=[
                dict(count=7, label="1w", step="day", stepmode="backward"),
                dict(count=1, label="1m", step="month", stepmode="backward"),
                dict(count=3, label="3m", step="month", stepmode="backward"),
                dict(step="all", label="All")
            ])
        )
    )
    
    return fig

# Keep existing prepare_chart_data function
def prepare_chart_data(symbol: str, days: int = 365) -> Dict:
    """Prepare all data for chart"""
    from kaggle_inspired_dashboard.data.data_service import DataService
    from kaggle_inspired_dashboard.data.advanced_feature_pipeline import engineer_all_features
    from kaggle_inspired_dashboard.models.direct_forecaster import DirectForecaster
    from kaggle_inspired_dashboard.models.prophet_model import ProphetModel
    from kaggle_inspired_dashboard.data.stl_decomposition import stl_decompose
    import logging
    
    logger = logging.getLogger(__name__)
    logger.info(f"Preparing ultimate chart data for {symbol}...")
    
    ds = DataService()
    data = ds.fetch_market_data(symbol, lookback_days=days)
    
    if data is None or data.empty:
        raise ValueError(f"Failed to fetch market data for {symbol}")
    
    data_features = engineer_all_features(data)
    
    feature_cols = [c for c in data_features.columns 
                    if c not in ['open','high','low','close','volume']]
    X = data_features[feature_cols].fillna(0)
    y = data_features['close']
    
    forecaster = DirectForecaster(horizons=[1,3,7,14,21,28])
    forecaster.train(X, y, n_jobs=-1)
    preds = forecaster.predict(X.iloc[-1:])
    preds = {h: float(p[0]) for h, p in preds.items()}
    
    prophet = ProphetModel()
    prophet.train(data, target_col='close')
    prophet_fc = prophet.predict(periods=28)
    
    trend, seasonal, residual = stl_decompose(data['close'], seasonal=13)
    
    logger.info("✓ All chart data prepared")
    
    return {
        'data': data,
        'symbol': symbol,
        'direct_predictions': preds,
        'prophet_forecast': prophet_fc,
        'stl_components': {'trend': trend, 'seasonal': seasonal, 'residual': residual},
        'features': X,
        'target': y
    }
