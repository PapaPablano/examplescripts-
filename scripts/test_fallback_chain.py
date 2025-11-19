#!/usr/bin/env python3
import sys, logging
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, '/Users/ericpeterson/Attention-Based Multi-Timeframe-Transformer')

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

print("=" * 100)
print("🧪 THREE-LEVEL FALLBACK CHAIN TEST")
print("=" * 100)

from main_production_system.dashboard.core.data_pipeline import get_data_and_features


def test_timescaledb_status():
    print("\n" + "=" * 100)
    print("📊 INFRASTRUCTURE STATUS")
    print("=" * 100 + "\n")
    try:
        from main_production_system.data_infrastructure.timescale_fetcher import get_fetcher
        from main_production_system.data_infrastructure.market_calendar import get_market_calendar
        fetcher = get_fetcher()
        calendar = get_market_calendar()
        ts_connected = fetcher.is_connected()
        print(f"TimescaleDB:        {'✅ CONNECTED' if ts_connected else '❌ NOT CONNECTED'}")
        print(f"Market Calendar:    ✅ INITIALIZED")
        print(f"Current time (ET):  {datetime.now(ZoneInfo('America/New_York')).strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Market Status:      {calendar.format_trading_status()}")
    except Exception as e:
        print(f"❌ Status check failed: {e}")


def test_fallback_chain():
    tests = [
        {'symbol': 'CRWD', 'timeframe': '1h', 'desc': 'CRWD 1h intraday', 'min_rows': 50},
        {'symbol': 'AAPL', 'timeframe': '1h', 'desc': 'AAPL 1h intraday', 'min_rows': 50},
        {'symbol': 'SPY', 'timeframe': '4h', 'desc': 'SPY 4h intraday', 'min_rows': 30},
    ]
    results = []
    for i, t in enumerate(tests, 1):
        print(f"\n{'─'*100}\nTEST {i}/{len(tests)}: {t['desc']}\n{'─'*100}")
        try:
            df_raw, df_features = get_data_and_features(
                symbol=t['symbol'], timeframe=t['timeframe'], force_refresh=False
            )
            rows = len(df_raw)
            rmin = df_raw['time'].min() if 'time' in df_raw.columns and rows else 'N/A'
            rmax = df_raw['time'].max() if 'time' in df_raw.columns and rows else 'N/A'
            fcnt = len(df_features.columns) if df_features is not None else 0
            print(f"\n✅ SUCCESS!")
            print(f"   Rows fetched:     {rows}")
            print(f"   Date range:       {rmin} to {rmax}")
            print(f"   Features:         {fcnt}")
            print(f"   Expected minimum: {t['min_rows']}")
            status = "✅ PASS" if rows >= t['min_rows'] else "⚠️  WARNING (few rows)"
            results.append({'test': f"{t['symbol']} {t['timeframe']}", 'status': status, 'rows': rows, 'features': fcnt})
        except Exception as e:
            print(f"\n❌ FAILED!   Error: {e}")
            results.append({'test': f"{t['symbol']} {t['timeframe']}", 'status': '❌ FAIL', 'rows': 0, 'features': 0})

    print(f"\n{'='*100}\nSUMMARY\n{'='*100}\n")
    print(f"{'Test':<20} {'Status':<20} {'Rows':<10} {'Features':<10}")
    print("-" * 100)
    for r in results:
        print(f"{r['test']:<20} {r['status']:<20} {r['rows']:<10} {r['features']:<10}")
    all_passed = all('✅' in r['status'] for r in results)
    print(f"\n{'='*100}")
    print("🎉 ALL TESTS PASSED!" if all_passed else "⚠️  SOME TESTS HAD WARNINGS/FAILURES")
    print(f"{'='*100}\n")


if __name__ == "__main__":
    test_timescaledb_status()
    test_fallback_chain()
    print("\n✅ Testing complete!")


