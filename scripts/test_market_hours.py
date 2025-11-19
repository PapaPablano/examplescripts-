"""Test market hours filtering"""

from datetime import datetime
from zoneinfo import ZoneInfo

# Add project root to path
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from main_production_system.data_infrastructure.market_calendar import get_market_calendar


def test_market_hours():
    """Test market hours filtering functionality"""
    
    calendar = get_market_calendar()
    
    # Test cases
    test_datetimes = [
        datetime(2024, 11, 4, 10, 0, tzinfo=ZoneInfo('UTC')),  # Monday 10:00 UTC (5:00 AM ET)
        datetime(2024, 11, 4, 14, 0, tzinfo=ZoneInfo('UTC')),  # Monday 14:00 UTC (9:00 AM ET)
        datetime(2024, 11, 4, 14, 30, tzinfo=ZoneInfo('UTC')), # Monday 14:30 UTC (9:30 AM ET - MARKET OPEN)
        datetime(2024, 11, 4, 20, 0, tzinfo=ZoneInfo('UTC')),  # Monday 20:00 UTC (3:00 PM ET)
        datetime(2024, 11, 4, 21, 0, tzinfo=ZoneInfo('UTC')),  # Monday 21:00 UTC (4:00 PM ET - MARKET CLOSE)
        datetime(2024, 11, 4, 22, 0, tzinfo=ZoneInfo('UTC')),  # Monday 22:00 UTC (5:00 PM ET - AFTER HOURS)
        datetime(2024, 11, 2, 14, 30, tzinfo=ZoneInfo('UTC')), # Saturday - NO TRADING
        datetime(2024, 11, 28, 14, 30, tzinfo=ZoneInfo('UTC')), # Thanksgiving - NO TRADING
    ]
    
    print("=" * 70)
    print("Market Hours Test Results")
    print("=" * 70)
    
    for dt in test_datetimes:
        is_trading_day = calendar.is_trading_day(dt.date())
        is_market_hours = calendar.is_market_hours(dt, session_type='regular')
        status = calendar.format_trading_status(dt)
        
        print(f"\n{dt} (UTC)")
        print(f"  Trading Day: {is_trading_day}")
        print(f"  Market Hours (Regular): {is_market_hours}")
        print(f"  Status: {status}")
    
    print("\n" + "=" * 70)
    print("Testing Trading Days Range")
    print("=" * 70)
    
    # Test trading days range
    trading_days = calendar.get_trading_days(
        start_date='2024-11-01',
        end_date='2024-11-30'
    )
    
    print(f"\nTrading days in November 2024: {len(trading_days)}")
    print(f"First 5: {trading_days[:5]}")
    print(f"Last 5: {trading_days[-5:]}")
    
    # Test next market open/close
    print("\n" + "=" * 70)
    print("Testing Next Market Open/Close")
    print("=" * 70)
    
    test_dt = datetime.now(ZoneInfo('America/New_York'))
    next_open = calendar.get_next_market_open(test_dt)
    next_close = calendar.get_next_market_close(test_dt)
    
    print(f"\nCurrent time (ET): {test_dt.strftime('%Y-%m-%d %I:%M %p')}")
    print(f"Next market open: {next_open.strftime('%Y-%m-%d %I:%M %p ET')}")
    print(f"Next market close: {next_close.strftime('%Y-%m-%d %I:%M %p ET')}")
    
    print("\n" + "=" * 70)
    print("✅ All tests completed!")
    print("=" * 70)


if __name__ == "__main__":
    test_market_hours()
