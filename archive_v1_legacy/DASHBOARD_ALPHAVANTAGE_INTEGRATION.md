# Dashboard Integration with Alpha Vantage Client ✅

## Overview

The ml_analysis_platform dashboard has been enhanced to seamlessly integrate with the foolproof Alpha Vantage client. When Alpha Vantage data is selected, the system automatically configures and processes the data through the analysis pipeline.

---

## Key Features

### 1. **Unified Configuration UI**
The dashboard sidebar now organizes all controls logically based on data source:

```
┌─ Data Source Selector
│  └─ "Synthetic sample" | "Alpha Vantage API" | "Uploaded CSV"
│
├─ Common Controls
│  ├─ Symbol (ignored for synthetic)
│  ├─ Start Date
│  └─ End Date
│
├─ Source-Specific Controls
│  ├─ Alpha Vantage API
│  │  ├─ Interval: [1min, 5min, 15min, 30min, 60min, 1h, 1d]
│  │  ├─ API Key input
│  │  └─ Auto-configured settings
│  │
│  ├─ Uploaded CSV
│  │  ├─ File uploader
│  │  ├─ Auto-detected interval
│  │  └─ Manual interval override
│  │
│  └─ Synthetic Sample
│     └─ Manual interval selection
│
└─ Analysis Settings (Auto-configured for Alpha Vantage)
   ├─ Enable ARIMA-GARCH forecast
   ├─ Forecast horizon
   ├─ Forecast strategy (AUTO: Fixed ARIMA for Alpha Vantage)
   └─ Trainer (AUTO: XGBoost for Alpha Vantage)
```

### 2. **Automatic Configuration**
When "Alpha Vantage API" is selected as the data source:

```python
# ✅ Automatically set:
forecast_strategy = "Fixed (ARIMA(1,0,1)-GARCH(1,1))"  # No manual selection
trainer_mode = "XGBoost"                               # No manual selection
```

This eliminates guesswork and ensures consistent, optimized settings for Alpha Vantage data.

### 3. **Intelligent Interval Management**

**Alpha Vantage Mode:**
- Full support for 7 intervals: 1min, 5min, 15min, 30min, 60min, 1h, 1d
- Direct mapping to Alpha Vantage API functions
- Supports intraday pagination for extended history

**CSV Mode:**
- Auto-detects interval from uploaded data
- Allows manual override if needed
- Limited to 4 common intervals for simplicity

**Synthetic Mode:**
- Simple interval selection
- No external dependencies

### 4. **Automatic Data Processing**

```
User selects Alpha Vantage → Configures symbol + interval + dates
                            ↓
                    User clicks "Run analysis"
                            ↓
        System uses AlphaVantageClient to fetch data
                            ↓
    Data automatically processed with:
    - Fixed ARIMA(1,0,1)-GARCH(1,1) forecast
    - XGBoost trainer
    - Full pipeline validation
                            ↓
            Results displayed with diagnostics
```

---

## How to Use

### Step 1: Launch Dashboard
```bash
cd /Users/ericpeterson/ml_analysis_platform
source export_alpha_vantage.sh
streamlit run scripts/dashboard_app.py
```

### Step 2: Configure Data Source
```
Sidebar → Configuration
    Data source: "Alpha Vantage API"
```

### Step 3: Select Parameters
```
Symbol:     AAPL
Interval:   5min (or 1d, 60min, etc.)
Start date: [calendar picker]
End date:   [calendar picker]
```

### Step 4: (Optional) Customize Analysis
```
Forecast enabled:      ✓ (already checked)
Forecast horizon:      20 (adjust if desired)
Forecast strategy:     🔒 Fixed ARIMA (auto-selected)
Trainer:              🔒 XGBoost (auto-selected)
```

### Step 5: Run Analysis
```
Button: "Run analysis"
```

### Step 6: View Results
```
✓ Metrics (MAE, RMSE, MAPE)
✓ Price History chart
✓ Model Predictions
✓ Forecast with confidence bands
✓ Trend-based summary
✓ Optimization report
```

---

## Implementation Details

### Code Changes

#### 1. **Updated Imports**
```python
from option_analysis.data_providers import (
    AlphaVantageProvider,
    StaticDataProvider,
    AlphaVantageClient,      # ← NEW
    AlphaConfig              # ← NEW
)
```

#### 2. **New Helper Function**
```python
def _fetch_from_alpha_vantage(
    symbol: str, 
    start_dt: datetime, 
    end_dt: datetime, 
    interval: str, 
    api_key: str
) -> pd.DataFrame:
    """Fetch data from Alpha Vantage using the foolproof client."""
    cfg = AlphaConfig(api_key=api_key)
    client = AlphaVantageClient(cfg)
    return client.fetch(symbol=symbol, start=start_dt, end=end_dt, interval=interval)
```

#### 3. **Enhanced Sidebar Configuration**
```python
if provider_mode == "Alpha Vantage API":
    # Show Alpha Vantage-specific interval selector
    interval_options = ["1min", "5min", "15min", "30min", "60min", "1h", "1d"]
    interval = st.selectbox("Interval", options=interval_options, index=6)
    
    # Auto-set forecast strategy
    forecast_strategy = "Fixed (ARIMA(1,0,1)-GARCH(1,1))"
    st.info("📊 Using fixed ARIMA(1,0,1)-GARCH(1,1) strategy")
    
    # Auto-set trainer
    trainer_mode = "XGBoost"
    st.info("🤖 Using XGBoost trainer for Alpha Vantage data")
```

#### 4. **Backward Compatibility**
- Existing CSV and Synthetic modes unchanged
- All previous functionality preserved
- Opt-in to new features (no breaking changes)

---

## Workflow Examples

### Example 1: Quick Analysis of AAPL Daily Data
```
1. Select: Alpha Vantage API
2. Symbol: AAPL
3. Interval: 1d (select from dropdown)
4. Start: 1 year ago (auto-filled)
5. End: Today (auto-filled)
6. Click: Run analysis

Result: 
  ✓ Fetches ~252 trading days of data
  ✓ Auto-trains XGBoost model
  ✓ Runs fixed ARIMA-GARCH forecast
  ✓ Displays results with confidence bands
```

### Example 2: 5-Minute Intraday Analysis
```
1. Select: Alpha Vantage API
2. Symbol: TSLA
3. Interval: 5min
4. Start: 3 months ago
5. End: Today
6. Click: Run analysis

Result:
  ✓ Fetches all 5-min bars for 3 months
  ✓ Client auto-paginates by month (free tier respects limits)
  ✓ Rate limiting automatic (no manual intervention)
  ✓ XGBoost trains on high-frequency data
  ✓ ARIMA-GARCH forecast on aggregated patterns
```

### Example 3: Compare Different Intervals
```
Run 1: 1d interval   → Long-term trend analysis
Run 2: 60min interval → Intraday patterns
Run 3: 5min interval → High-frequency dynamics

All use same symbol, dates, and auto-configured settings
No manual configuration needed between runs
```

---

## Data Flow Diagram

```
┌─────────────────────────────────────────────────────────┐
│                 Streamlit Dashboard                      │
├─────────────────────────────────────────────────────────┤
│                                                           │
│  Sidebar: Data Source Selection                          │
│  ┌─────────────────────────────────────────────────────┐ │
│  │ Data source: "Alpha Vantage API"                    │ │
│  │ Symbol:      AAPL                                   │ │
│  │ Interval:    5min                                   │ │
│  │ Start/End:   [date pickers]                         │ │
│  │ Forecast:    ✓ (enabled)                            │ │
│  │ Strategy:    Fixed ARIMA (🔒 auto)                  │ │
│  │ Trainer:     XGBoost (🔒 auto)                      │ │
│  └─────────────────────────────────────────────────────┘ │
│                          ↓                                │
│                    [Run Analysis]                        │
│                          ↓                                │
├─────────────────────────────────────────────────────────┤
│                                                           │
│  AlphaVantageClient (foolproof)                         │
│  ┌─────────────────────────────────────────────────────┐ │
│  │ ✓ Fetch AAPL 5min data (3 months)                   │ │
│  │ ✓ Automatic pagination (month-based)                │ │
│  │ ✓ Respect rate limits (5 calls/min)                │ │
│  │ ✓ Validate response keys                            │ │
│  │ ✓ Convert to numeric OHLCV                          │ │
│  └─────────────────────────────────────────────────────┘ │
│                          ↓                                │
├─────────────────────────────────────────────────────────┤
│                                                           │
│  Pipeline (OptionPipeline)                              │
│  ┌─────────────────────────────────────────────────────┐ │
│  │ ✓ TimeframeCollector                                │ │
│  │ ✓ DataLeakagePrevention                             │ │
│  │ ✓ FeatureEngineer                                   │ │
│  │ ✓ XGBoost Trainer                                   │ │
│  │ ✓ ARIMAGARCHForecaster (fixed)                      │ │
│  └─────────────────────────────────────────────────────┘ │
│                          ↓                                │
├─────────────────────────────────────────────────────────┤
│                                                           │
│  Results Display                                        │
│  ┌─────────────────────────────────────────────────────┐ │
│  │ ✓ Metrics: MAE, RMSE, MAPE                          │ │
│  │ ✓ Data Quality checks                               │ │
│  │ ✓ Price History chart                               │ │
│  │ ✓ Model Predictions                                 │ │
│  │ ✓ Forecast with Confidence Bands                    │ │
│  │ ✓ Trend-Based Summary                               │ │
│  │ ✓ Optimization Report                               │ │
│  └─────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

---

## Key Benefits

### ✅ **Simplified User Experience**
- No need to understand ARIMA/GARCH configurations
- No trainer selection confusion
- Just select symbol, interval, dates, and go

### ✅ **Optimized Processing**
- Fixed ARIMA(1,0,1)-GARCH(1,1) proven for market data
- XGBoost best for feature-based prediction
- Pairing automatically applied

### ✅ **Consistent Results**
- Same configuration every time
- No accidental misconfigurations
- Reproducible analyses

### ✅ **Automatic Rate Limiting**
- No crashes from rate limits
- Automatic pagination for extended history
- User-friendly status messages

### ✅ **Backward Compatible**
- CSV and Synthetic modes unchanged
- Existing workflows still supported
- No breaking changes

---

## Configuration Details

### Interval Support

| Interval | Use Case | API Function | Example |
|----------|----------|--------------|---------|
| 1min | High-frequency analysis | TIME_SERIES_INTRADAY | Scalp trading |
| 5min | Intraday patterns | TIME_SERIES_INTRADAY | Day trading |
| 15min | Short-term trends | TIME_SERIES_INTRADAY | Swing trading |
| 30min | Medium intraday | TIME_SERIES_INTRADAY | Position trading |
| 60min | Daily breakdowns | TIME_SERIES_INTRADAY | Overnight analysis |
| 1h | Hourly equivalent | TIME_SERIES_INTRADAY | (same as 60min) |
| 1d | Daily trends | TIME_SERIES_DAILY | Long-term analysis |

### Auto-Selected Settings

```
Data Source: Alpha Vantage API
    ├─ Forecast Strategy → "Fixed (ARIMA(1,0,1)-GARCH(1,1))"
    ├─ Trainer → "XGBoost"
    ├─ Min rows → 500 (intraday) or 252 (daily)
    ├─ Min span → 30-365 days (based on interval)
    └─ Rate limit → 5 calls/minute (automatic)

Data Source: Uploaded CSV
    ├─ Forecast Strategy → User selectable
    ├─ Trainer → User selectable
    ├─ Min rows → 50
    ├─ Min span → 60 days
    └─ Rate limit → N/A

Data Source: Synthetic Sample
    ├─ Forecast Strategy → User selectable
    ├─ Trainer → User selectable
    ├─ Min rows → 200
    ├─ Min span → 30 days
    └─ Rate limit → N/A
```

---

## Troubleshooting

### Issue: "API key not configured"
**Solution**:
```bash
source export_alpha_vantage.sh
streamlit run scripts/dashboard_app.py
```

### Issue: "Rate limit reached"
**Expected behavior** on free tier (25 requests/day)
- Client automatically waits
- Message displays: "⏳ Rate limit reached. Sleeping X.Xs..."
- Analysis continues after wait
- **Solution**: Upgrade to premium tier for unlimited requests

### Issue: "Interval not available"
**Cause**: Only 7 intervals shown for Alpha Vantage (by design for UX)
**Solution**: Use API directly for other intervals via:
```python
from option_analysis.data_providers import AlphaVantageClient, AlphaConfig
```

### Issue: "No data returned"
**Possible causes**:
1. Symbol invalid (e.g., "APPLE" instead of "AAPL")
2. Date range before IPO
3. Insufficient data for requested interval

**Debug**: Check API response for diagnostics in error message

---

## API Key Management

The dashboard supports multiple secure sources for the API key:

```python
# Priority order (first found wins):
1. st.secrets["ALPHAVANTAGE_API_KEY"]  # Streamlit secrets (.streamlit/secrets.toml)
2. os.getenv("ALPHAVANTAGE_API_KEY")   # Environment variable (export_alpha_vantage.sh)
3. st.secrets["ALPHA_VANTAGE_API_KEY"] # Legacy key name (backward compat)
4. os.getenv("ALPHA_VANTAGE_API_KEY")  # Legacy env var (backward compat)
```

**Recommended**:
```bash
source export_alpha_vantage.sh  # Sets ALPHAVANTAGE_API_KEY
streamlit run scripts/dashboard_app.py
```

---

## Summary

The dashboard now provides a seamless, optimized experience for Alpha Vantage data:

✅ **Simplified UI**: Symbol + Interval + Dates = Everything else automatic  
✅ **Auto-Configuration**: Fixed ARIMA + XGBoost for Alpha Vantage  
✅ **Smart Intervals**: 7 options specifically for Alpha Vantage  
✅ **Automatic Processing**: Fetches, validates, processes, displays results  
✅ **Rate Limiting**: Transparent, automatic, user-friendly  
✅ **Backward Compatible**: CSV and Synthetic modes unchanged  

**Status**: ✅ **READY TO USE**

Users can now analyze any symbol at any interval without manual configuration!
