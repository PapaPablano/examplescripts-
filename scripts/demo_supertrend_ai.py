"""Demonstration of SuperTrend AI indicator functionality.

Shows how the indicator works, what signals it generates, and how to interpret
the features for trading decisions.
"""

from __future__ import annotations

import sys
from pathlib import Path
import pandas as pd
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from option_analysis.supertrend_ai import SuperTrendAI, calculate_supertrend_ai_features


def load_sample_data(csv_path: str) -> pd.DataFrame:
    """Load and prepare sample data."""
    df = pd.read_csv(csv_path)
    
    # Normalize column names
    df = df.rename(columns={
        'Open': 'open', 'High': 'high', 'Low': 'low',
        'Close': 'close', 'Volume': 'volume'
    })
    
    # Handle timestamp
    if 'timestamp' not in df.columns:
        if 'time' in df.columns:
            df['timestamp'] = pd.to_datetime(df['time'], unit='s')
            df = df.drop(columns=['time'])
    
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df = df.sort_values('timestamp').reset_index(drop=True)
    
    # Keep only OHLC columns
    essential = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
    df = df[[col for col in essential if col in df.columns]].copy()
    
    # Ensure numeric
    for col in ['open', 'high', 'low', 'close', 'volume']:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    return df.dropna(subset=['open', 'high', 'low', 'close'])


def demo_basic_usage(df: pd.DataFrame, symbol: str):
    """Demonstrate basic SuperTrend AI usage."""
    print(f"\n{'=' * 80}")
    print(f"DEMO 1: Basic SuperTrend AI Usage ({symbol})")
    print(f"{'=' * 80}")
    
    # Initialize SuperTrend AI
    st_ai = SuperTrendAI(
        df=df,
        atr_length=10,
        min_mult=1.0,
        max_mult=5.0,
        step=0.5,
        perf_alpha=10.0,
        from_cluster='Best',
    )
    
    # Calculate
    result_df, info = st_ai.calculate()
    
    # Display configuration info
    print(f"\nSuperTrend AI Configuration:")
    print(f"  ATR Length: 10")
    print(f"  Factor Range: 1.0 to 5.0 (step 0.5)")
    print(f"  Factors Tested: {len(st_ai.factors)}")
    print(f"  Performance Smoothing: 10.0")
    print(f"  Cluster Selection: Best")
    
    print(f"\nOptimization Results:")
    print(f"  Optimal ATR Multiplier: {info['target_factor']:.2f}")
    print(f"  Performance Index: {info['performance_index']:.6f}")
    
    print(f"\nCluster Mapping:")
    for cluster_id, cluster_name in info['cluster_mapping'].items():
        factors = info['clusters'][cluster_id]
        perfs = info['perf_clusters'][cluster_id]
        avg_perf = np.mean(perfs) if perfs else 0
        print(f"  {cluster_name:8s}: {len(factors):2d} factors, avg perf = {avg_perf:8.4f}")
    
    # Show recent data with SuperTrend
    print(f"\n{'=' * 80}")
    print(f"Recent SuperTrend AI Signals (Last 20 bars)")
    print(f"{'=' * 80}")
    
    recent = result_df.tail(20).copy()
    recent['price_vs_st'] = recent['close'] - recent['supertrend']
    
    display_cols = ['timestamp', 'close', 'supertrend', 'trend', 'signal', 'price_vs_st']
    if 'timestamp' in recent.columns:
        recent['timestamp'] = recent['timestamp'].dt.strftime('%Y-%m-%d')
    
    # Format for display
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', None)
    pd.set_option('display.float_format', '{:.2f}'.format)
    
    print(recent[display_cols].to_string(index=False))
    
    # Count signals
    buy_signals = (result_df['signal'] == 1).sum()
    sell_signals = (result_df['signal'] == -1).sum()
    
    print(f"\n{'=' * 80}")
    print(f"Signal Summary")
    print(f"{'=' * 80}")
    print(f"Total Bars: {len(result_df)}")
    print(f"Buy Signals: {buy_signals}")
    print(f"Sell Signals: {sell_signals}")
    print(f"Bullish Periods: {(result_df['trend'] == 1).sum()} bars ({(result_df['trend'] == 1).sum() / len(result_df) * 100:.1f}%)")
    print(f"Bearish Periods: {(result_df['trend'] == 0).sum()} bars ({(result_df['trend'] == 0).sum() / len(result_df) * 100:.1f}%)")
    
    return result_df, info


def demo_feature_usage(df: pd.DataFrame, symbol: str):
    """Demonstrate how SuperTrend AI features are used for ML."""
    print(f"\n{'=' * 80}")
    print(f"DEMO 2: SuperTrend AI Features for Machine Learning ({symbol})")
    print(f"{'=' * 80}")
    
    # Generate features
    features = calculate_supertrend_ai_features(
        df,
        atr_length=10,
        min_mult=1.0,
        max_mult=5.0,
        step=0.5,
        perf_alpha=10.0,
        from_cluster='Best',
    )
    
    print(f"\nGenerated Features:")
    for i, col in enumerate(features.columns, 1):
        print(f"  {i}. {col}")
    
    print(f"\nFeature Statistics (Last 100 bars):")
    print(features.tail(100).describe().T.to_string())
    
    # Show correlation with price
    print(f"\n{'=' * 80}")
    print(f"Feature Correlation with Price")
    print(f"{'=' * 80}")
    
    combined = pd.concat([df[['close']], features], axis=1)
    correlations = combined.tail(100).corr()['close'].sort_values(ascending=False)
    
    print("\nCorrelation with Close Price:")
    for feat, corr in correlations.items():
        if feat != 'close':
            print(f"  {feat:30s}: {corr:7.4f}")
    
    return features


def demo_signal_interpretation(result_df: pd.DataFrame, symbol: str):
    """Show how to interpret SuperTrend AI signals."""
    print(f"\n{'=' * 80}")
    print(f"DEMO 3: Signal Interpretation ({symbol})")
    print(f"{'=' * 80}")
    
    # Find all buy signals
    buy_signals = result_df[result_df['signal'] == 1].copy()
    
    if len(buy_signals) > 0:
        print(f"\nBuy Signals Detected: {len(buy_signals)}")
        print("\nLast 5 Buy Signals:")
        
        display = buy_signals.tail(5).copy()
        if 'timestamp' in display.columns:
            display['timestamp'] = display['timestamp'].dt.strftime('%Y-%m-%d')
        
        display['st_level'] = display['supertrend']
        display['distance'] = display['close'] - display['supertrend']
        
        print(display[['timestamp', 'close', 'st_level', 'distance']].to_string(index=False))
        
        print("\nInterpretation:")
        print("  • Buy Signal = Price crossed ABOVE trailing stop")
        print("  • 'distance' shows how far price is above support")
        print("  • Positive distance = bullish momentum")
    
    # Find all sell signals
    sell_signals = result_df[result_df['signal'] == -1].copy()
    
    if len(sell_signals) > 0:
        print(f"\nSell Signals Detected: {len(sell_signals)}")
        print("\nLast 5 Sell Signals:")
        
        display = sell_signals.tail(5).copy()
        if 'timestamp' in display.columns:
            display['timestamp'] = display['timestamp'].dt.strftime('%Y-%m-%d')
        
        display['st_level'] = display['supertrend']
        display['distance'] = display['close'] - display['supertrend']
        
        print(display[['timestamp', 'close', 'st_level', 'distance']].to_string(index=False))
        
        print("\nInterpretation:")
        print("  • Sell Signal = Price crossed BELOW trailing stop")
        print("  • 'distance' shows how far price is below resistance")
        print("  • Negative distance = bearish momentum")
    
    # Current market state
    print(f"\n{'=' * 80}")
    print(f"Current Market State")
    print(f"{'=' * 80}")
    
    latest = result_df.iloc[-1]
    current_trend = "BULLISH" if latest['trend'] == 1 else "BEARISH"
    current_price = latest['close']
    current_st = latest['supertrend']
    distance = current_price - current_st
    distance_pct = (distance / current_price) * 100
    
    print(f"\nAs of: {latest.get('timestamp', 'Latest')}")
    print(f"  Current Price: ${current_price:.2f}")
    print(f"  Trailing Stop: ${current_st:.2f}")
    print(f"  Distance: ${distance:.2f} ({distance_pct:+.2f}%)")
    print(f"  Trend: {current_trend}")
    
    if latest['trend'] == 1:
        print(f"\n  → INTERPRETATION: Price is above trailing stop")
        print(f"  → POSITION: Long (bullish)")
        print(f"  → STOP LOSS: ${current_st:.2f}")
        print(f"  → ACTION: Hold long, exit if price closes below ${current_st:.2f}")
    else:
        print(f"\n  → INTERPRETATION: Price is below trailing stop")
        print(f"  → POSITION: Short or cash (bearish)")
        print(f"  → RESISTANCE: ${current_st:.2f}")
        print(f"  → ACTION: Stay out or short, enter long if price closes above ${current_st:.2f}")


def demo_adaptive_behavior(df: pd.DataFrame, symbol: str):
    """Show how SuperTrend AI adapts to market conditions."""
    print(f"\n{'=' * 80}")
    print(f"DEMO 4: Adaptive Behavior ({symbol})")
    print(f"{'=' * 80}")
    
    # Compare different cluster selections
    configs = ['Best', 'Average', 'Worst']
    results = {}
    
    for config in configs:
        st_ai = SuperTrendAI(
            df=df,
            atr_length=10,
            min_mult=1.0,
            max_mult=5.0,
            step=0.5,
            perf_alpha=10.0,
            from_cluster=config,
        )
        result_df, info = st_ai.calculate()
        results[config] = {
            'factor': info['target_factor'],
            'signals': (result_df['signal'] != 0).sum(),
            'bullish_pct': (result_df['trend'] == 1).sum() / len(result_df) * 100,
        }
    
    print("\nCluster Selection Comparison:")
    print(f"{'Cluster':<10s} {'Factor':<8s} {'Signals':<8s} {'Bullish %':<10s}")
    print("-" * 40)
    for config, data in results.items():
        print(f"{config:<10s} {data['factor']:<8.2f} {data['signals']:<8d} {data['bullish_pct']:<10.1f}")
    
    print("\nInterpretation:")
    print("  • Best Cluster: Uses highest-performing factors (tighter stops)")
    print("  • Average Cluster: Balanced approach")
    print("  • Worst Cluster: Uses lowest-performing factors (wider stops)")
    print("  • Different factors = different sensitivity to price movements")


def main():
    """Run all SuperTrend AI demos."""
    # Use CRWD data for demo
    csv_path = Path("CRWD_daily.csv")
    
    if not csv_path.exists():
        print(f"❌ Error: {csv_path} not found")
        print("Please ensure CRWD_daily.csv is in the current directory")
        return
    
    print("Loading sample data...")
    df = load_sample_data(str(csv_path))
    symbol = "CRWD"
    
    print(f"Loaded {len(df)} bars of {symbol} data")
    print(f"Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
    
    # Run demos
    result_df, info = demo_basic_usage(df, symbol)
    features = demo_feature_usage(df, symbol)
    demo_signal_interpretation(result_df, symbol)
    demo_adaptive_behavior(df, symbol)
    
    print(f"\n{'=' * 80}")
    print("DEMO COMPLETE")
    print(f"{'=' * 80}")
    print("\nKey Takeaways:")
    print("  1. SuperTrend AI automatically finds optimal ATR multiplier via clustering")
    print("  2. Generates clear buy/sell signals based on price vs trailing stop")
    print("  3. Produces 7 ML features: supertrend, trend, ama, signal, distance, upper, lower")
    print("  4. Adapts to market conditions through performance-based factor selection")
    print("  5. Can be tuned for different sensitivities (Best/Average/Worst clusters)")
    print("\nReady for integration into your ML pipeline!")


if __name__ == '__main__':
    main()
