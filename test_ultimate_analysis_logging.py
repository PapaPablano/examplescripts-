"""
Test Ultimate Analysis to see logs
"""
import logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s | %(name)s | %(message)s')

print("\n" + "="*70)
print("TESTING ULTIMATE ANALYSIS DATA PREPARATION")
print("="*70 + "\n")

from kaggle_inspired_dashboard.components.ultimate_chart import prepare_chart_data

# Test with AAPL
symbol = "AAPL"
days = 90

print(f"📊 Fetching and preparing data for {symbol} (last {days} days)\n")

try:
    result = prepare_chart_data(symbol, days)
    
    print("\n" + "="*70)
    print("✅ SUCCESS - Data prepared successfully!")
    print("="*70)
    
    print(f"\nData shape: {result['data'].shape}")
    print(f"Symbol: {result['symbol']}")
    print(f"Direct predictions: {list(result['direct_predictions'].keys())}")
    print(f"Prophet forecast: {result['prophet_forecast'].shape}")
    print(f"STL components: {list(result['stl_components'].keys())}")
    
except Exception as e:
    print("\n" + "="*70)
    print(f"❌ ERROR: {e}")
    print("="*70)
    import traceback
    traceback.print_exc()
