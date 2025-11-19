# Dashboard Known Limitations

## 📋 Current System Limitations

### 1. Intraday Data Lag

**Issue:**
- Hourly data updates at the top of each hour
- Dashboard at 2:44 PM shows 2:00 PM data (expected behavior)

**Details:**
- Data providers (Polygon, Yahoo Finance) typically update hourly bars at the top of the hour
- For true real-time data, you need 1-minute bars or a real-time data subscription
- Different subscription tiers provide different update frequencies

**Workaround:**
- Use the "Data Freshness Indicator" to see exactly how old the data is
- Consider that intraday strategies should account for this delay
- For backtesting, this is not an issue as historical data is complete

**Future Enhancement:**
- Add support for 1-minute bars (requires different API tier)
- Implement real-time WebSocket connections for live updates
- Add configurable update frequency settings

---

### 2. Weekend/Holiday Handling

**Issue:**
- Currently only removes weekends (Saturday/Sunday)
- Does not account for US market holidays

**Missing Holidays:**
- New Year's Day
- Martin Luther King Jr. Day
- Presidents' Day
- Good Friday
- Memorial Day
- Juneteenth
- Independence Day (July 4th)
- Labor Day
- Thanksgiving
- Christmas Day

**Impact:**
- Holiday candles may appear in data as regular trading days
- This can skew indicators and technical analysis
- Forecasts may be less accurate around holidays

**Current Behavior:**
- Weekend filtering: ✅ Implemented
- Holiday filtering: ❌ Not implemented

**Future Enhancement:**
- Integrate US market holiday calendar (e.g., `pandas_market_calendars`)
- Automatically remove holiday candles
- Show holiday notices in UI

**Example Code:**
```python
from pandas_market_calendars import get_calendar
nyse = get_calendar('NYSE')
holidays = nyse.holidays()
```

---

### 3. Pre-Market Data

**Issue:**
- Pre-market data (4:00 AM - 9:30 AM ET) is currently removed
- Some traders want to see pre-market activity

**Current Behavior:**
- Market hours filter: 8:30 AM - 3:00 PM CST (9:30 AM - 4:00 PM ET)
- Pre-market: ❌ Removed
- Regular hours: ✅ Included
- After-hours: ❌ Removed

**Trading Hours:**
- Pre-market: 4:00 AM - 9:30 AM ET
- Regular: 9:30 AM - 4:00 PM ET
- After-hours: 4:00 PM - 8:00 PM ET

**Future Enhancement:**
- Add toggle: "Include pre-market/after-hours"
- Separate display for extended hours data
- Show pre-market volume and price movements

**User Request:**
- Add option to include pre-market in analysis
- Keep default as market hours only (current behavior)
- Allow users to toggle extended hours on/off

---

### 4. Timezone Display

**Issue:**
- Timestamps shown in source timezone (CST for current implementation)
- No user preference for timezone display

**Current Behavior:**
- Data stored in: CST (Central Standard Time)
- Displayed in: CST
- No timezone conversion options

**User Impact:**
- Users in different timezones must manually convert
- Confusion about "market hours" when viewing from different timezone
- Data freshness indicator shows CST, which may not match user's local time

**Future Enhancement:**
- Add user preference: "Display timezone:"
  - Options: ET (Eastern Time) / CST (Central Time) / PT (Pacific Time) / UTC
- Automatically convert all timestamps to selected timezone
- Show both local and market timezone in tooltips
- Update market hours display to match selected timezone

**Implementation Note:**
- Use `pytz` or `zoneinfo` (Python 3.9+) for timezone conversion
- Store data in UTC internally, convert for display
- Update all timestamp displays when timezone changes

---

## 🎯 Recommended Enhancements Priority

### High Priority
1. ✅ **Data Freshness Indicator** - COMPLETED
2. ⚠️ **Holiday Calendar Integration** - Recommended
3. ⚠️ **Timezone Preference** - User Experience Improvement

### Medium Priority
4. **Pre-Market Toggle** - Nice to have for advanced users
5. **Real-Time Updates** - Requires infrastructure changes

### Low Priority
6. **Multiple Timezone Display** - Show multiple timezones simultaneously

---

## 📝 Implementation Notes

### For Developers

**Adding Holiday Calendar:**
```python
# Add to requirements.txt
pandas_market_calendars>=4.3.0

# Usage
from pandas_market_calendars import get_calendar
import pandas as pd

nyse = get_calendar('NYSE')
holidays = nyse.holidays()
df_filtered = df[~df['Date'].dt.date.isin(holidays)]
```

**Adding Timezone Preference:**
```python
# In sidebar
timezone_pref = st.selectbox(
    "Display Timezone",
    options=["ET", "CST", "PT", "UTC"],
    index=1  # Default to CST
)

# Convert timestamps
import pytz
tz_map = {
    "ET": pytz.timezone('US/Eastern'),
    "CST": pytz.timezone('US/Central'),
    "PT": pytz.timezone('US/Pacific'),
    "UTC": pytz.UTC
}
target_tz = tz_map[timezone_pref]
df['Date_display'] = df['Date'].dt.tz_localize('US/Central').dt.tz_convert(target_tz)
```

---

## 🔄 Version History

- **2025-01-XX**: Initial limitations documentation
- **2025-01-XX**: Added Data Freshness Indicator ✅
- **Future**: Holiday calendar integration planned
- **Future**: Timezone preference planned
