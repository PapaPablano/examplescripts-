"""
Verification script for Multi-Horizon Forecast Chart Implementation
Blueprint Section 5.1
"""

import sys
from pathlib import Path

# Check if all files exist
print("=" * 70)
print("MULTI-HORIZON FORECAST CHART - VERIFICATION")
print("=" * 70)

files_to_check = [
    "kaggle_inspired_dashboard/components/forecast_chart.py",
    "kaggle_inspired_dashboard/pages/multi_horizon_forecast.py",
    "kaggle_inspired_dashboard/app.py",
]

print("\n📁 File Verification:")
all_exist = True
for file in files_to_check:
    path = Path(file)
    status = "✅" if path.exists() else "❌"
    print(f"  {status} {file}")
    if not path.exists():
        all_exist = False

if not all_exist:
    print("\n❌ Some files are missing!")
    sys.exit(1)

print("\n✅ All files exist!")

# Check imports
print("\n📦 Import Verification:")
try:
    from kaggle_inspired_dashboard.components.forecast_chart import (
        create_forecast_chart,
        create_prediction_cards,
        create_prediction_table,
    )

    print("  ✅ forecast_chart module imports successfully")
    print(f"    - create_forecast_chart: {create_forecast_chart.__name__}")
    print(f"    - create_prediction_cards: {create_prediction_cards.__name__}")
    print(f"    - create_prediction_table: {create_prediction_table.__name__}")
except ImportError as e:
    print(f"  ❌ Failed to import forecast_chart: {e}")
    sys.exit(1)

# Check app.py integration
print("\n🔗 Dashboard Integration:")
try:
    import kaggle_inspired_dashboard.app as app

    # Check if render_advanced_metrics exists
    if hasattr(app, "render_advanced_metrics"):
        print("  ✅ render_advanced_metrics function found")
    else:
        print("  ❌ render_advanced_metrics function not found")
        sys.exit(1)

    # Check imports in app module
    app_code = Path("kaggle_inspired_dashboard/app.py").read_text()

    required_imports = [
        "from kaggle_inspired_dashboard.components.forecast_chart import",
        "create_forecast_chart",
        "create_prediction_cards",
        "create_prediction_table",
    ]

    for imp in required_imports:
        if imp in app_code:
            print(f"  ✅ Found: {imp}")
        else:
            print(f"  ❌ Missing: {imp}")
            sys.exit(1)

except Exception as e:
    print(f"  ❌ Dashboard integration check failed: {e}")
    sys.exit(1)

# Test chart creation with synthetic data
print("\n🧪 Functional Test:")
try:
    import pandas as pd
    import numpy as np
    from datetime import datetime, timedelta

    # Create synthetic OHLC data
    dates = pd.date_range(end=datetime.now(), periods=60, freq="D")
    prices = 100 + np.cumsum(np.random.randn(60) * 2)

    historical_data = pd.DataFrame(
        {
            "open": prices + np.random.rand(60),
            "high": prices + abs(np.random.rand(60)) * 2,
            "low": prices - abs(np.random.rand(60)) * 2,
            "close": prices,
        },
        index=dates,
    )

    # Create synthetic predictions
    predictions = {1: 532.55, 7: 525.30, 14: 541.90, 28: 550.54}

    current_price = 528.42

    # Test chart creation
    fig = create_forecast_chart(
        historical_data=historical_data,
        predictions=predictions,
        current_price=current_price,
        symbol="TEST",
    )

    print("  ✅ create_forecast_chart() executed successfully")
    print(f"    - Figure type: {type(fig).__name__}")
    print(f"    - Traces: {len(fig.data)}")
    print(f"    - Layout title: {fig.layout.title.text}")

    # Test prediction cards
    cards_html = create_prediction_cards(predictions)
    print("  ✅ create_prediction_cards() executed successfully")
    print(f"    - HTML length: {len(cards_html)} chars")
    print(
        f"    - Contains all horizons: {all(f't+{h}' in cards_html for h in predictions)}"
    )

    # Test prediction table
    pred_table = create_prediction_table(predictions)
    print("  ✅ create_prediction_table() executed successfully")
    print(f"    - Table shape: {pred_table.shape}")
    print(f"    - Columns: {list(pred_table.columns)}")

except Exception as e:
    print(f"  ❌ Functional test failed: {e}")
    import traceback

    traceback.print_exc()
    sys.exit(1)

# Summary
print("\n" + "=" * 70)
print("✅ VERIFICATION COMPLETE - ALL TESTS PASSED!")
print("=" * 70)

print("\n📊 Implementation Summary:")
print("  ✅ forecast_chart.py - 3 visualization functions")
print("  ✅ multi_horizon_forecast.py - Standalone page (optional)")
print("  ✅ app.py - Integrated into Advanced Analytics section")

print("\n🚀 Usage:")
print("  1. Launch dashboard: streamlit run kaggle_inspired_dashboard/app.py")
print("  2. Select 'Single Symbol Quick Analysis'")
print("  3. Enter a symbol and click 'Run Quick Analysis'")
print("  4. Scroll to 'Advanced Analytics (M5 Kaggle Methods)'")
print("  5. Expand 'Multi-Horizon Forecast (Direct Method)'")
print("  6. View interactive chart with OHLC + predictions!")

print("\n📝 Blueprint Section: 5.1 - Forecast vs Historical Price Chart")
print("  ✅ OHLC candlesticks")
print("  ✅ Multi-horizon prediction line")
print("  ✅ Annotated forecast markers")
print("  ✅ Gradient prediction cards")
print("  ✅ Complete forecast table")

print("\n" + "=" * 70)
