# Dashboard Verification Checklist

## ✅ Verification Steps

### 1. Refresh Dashboard → Load CRWD (1h, 30d)

**Steps:**
1. Open the Trading Dashboard
2. Select symbol: **CRWD**
3. Select timeframe: **1h**
4. Select lookback: **30 days**
5. Click "🔄 Refresh Data"

**Report:**
- ✅ Dashboard Last Close: $_____
- ✅ Dashboard Last Timestamp: _____

**Location:** Check the "KEY METRICS" section at the top of the page

---

### 2. Check "Market Hours Filtering" Expander

**Steps:**
1. After data loads, locate the expander: **"📊 Market Hours Filtering"**
2. Click to expand
3. Review the before/after statistics

**Report:**
- ✅ Rows before filtering: _____
- ✅ Rows after filtering: _____
- ✅ After-hours candles removed: _____ (difference)

**Expected Behavior:**
- For 1h data over 30 days with market hours filtering:
  - Market hours: 8:30 AM - 3:00 PM CST (Mon-Fri)
  - Weekend candles should be removed
  - Pre-market (before 8:30 AM) candles should be removed
  - After-hours (after 3:00 PM) candles should be removed

---

### 3. Compare with Yahoo Finance

**Steps:**
1. Go to: https://finance.yahoo.com/quote/CRWD
2. Note the "Previous Close" price
3. Compare with dashboard "Latest Close"

**Report:**
- ✅ Yahoo Finance Close: $_____
- ✅ Match: YES / NO

**Note:** 
- If within market hours, prices should be very close
- If after market close, prices should match exactly (or very close, within $0.01-0.02)
- Small discrepancies may occur due to:
  - Rounding differences
  - Data provider differences
  - Timing differences (Yahoo shows last close, dashboard shows last candle close)

---

## 📊 Data Freshness Indicator

**New Feature Added:**
A data freshness indicator now appears after the Key Metrics section showing:
- 🟢 LIVE (< 5 minutes old)
- 🟡 RECENT (< 60 minutes old)
- 🔴 DELAYED (> 60 minutes old)

**What to Check:**
- Does the indicator appear after the metrics?
- Is the timestamp correct?
- Does the "minutes ago" calculation match expectations?

---

## ⚠️ Known Limitations (See LIMITATIONS.md)

See `LIMITATIONS.md` for detailed documentation of current system limitations.
