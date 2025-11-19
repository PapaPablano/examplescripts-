# TimescaleDB Quick Start Guide

## ✅ Test Results

The market calendar test passed successfully! All functionality is working:

- ✅ Trading day detection (M-F, excluding holidays)
- ✅ Market hours validation (9:30 AM - 4:00 PM ET)
- ✅ Weekend/holiday exclusion
- ✅ Timezone handling (UTC → ET conversion)
- ✅ Status formatting
- ✅ Trading days range queries
- ✅ Next market open/close calculations

**Note:** `pandas_market_calendars` is not installed, but the fallback calendar works correctly.

## 🚀 Quick Setup Steps

### 1. Install Dependencies

```bash
pip install pandas_market_calendars holidays psycopg2-binary
```

### 2. Configure Database Connection

**Option A: Interactive Setup (Recommended)**
```bash
source scripts/configure_timescaledb.sh
```

**Option B: Manual Environment Variables**
```bash
export TIMESCALEDB_HOST=localhost
export TIMESCALEDB_PORT=5432
export TIMESCALEDB_DATABASE=timescale
export TIMESCALEDB_USER=postgres
export TIMESCALEDB_PASSWORD=your_password
```

**Option C: Streamlit Secrets** (For Dashboard)
Add to `.streamlit/secrets.toml`:
```toml
[TIMESCALEDB]
HOST = "localhost"
PORT = 5432
DATABASE = "timescale"
USER = "postgres"
PASSWORD = "your_password"
```

### 3. Create Database (if needed)

```sql
CREATE DATABASE timescale;
\c timescale
CREATE EXTENSION IF NOT EXISTS timescaledb;
```

### 4. Run Schema Setup

```bash
python3 scripts/setup_timescaledb_schema.py
```

This will:
- Create the `market_calendar` table
- Populate trading days for 2024-2030
- Mark holidays and early closes
- Create indexes for fast lookups

### 5. Verify Setup

```bash
# Test market calendar (doesn't require TimescaleDB)
python3 scripts/test_market_hours.py

# Verify database (requires TimescaleDB)
psql -U postgres -d timescale -c "SELECT COUNT(*) FROM market_calendar WHERE is_trading_day = TRUE;"
```

## 📋 Files Created

1. **`scripts/setup_timescaledb_schema.py`** - Automated schema setup
2. **`scripts/configure_timescaledb.sh`** - Interactive configuration helper
3. **`scripts/test_market_hours.py`** - Market calendar validation
4. **`main_production_system/data_infrastructure/TIMESCALEDB_SETUP.md`** - Detailed setup guide

## 🔧 Troubleshooting

### Connection Issues

```bash
# Check if PostgreSQL is running
brew services list | grep postgresql  # macOS
sudo systemctl status postgresql     # Linux

# Test connection manually
psql -U postgres -h localhost -d timescale
```

### Missing Packages

```bash
pip install psycopg2-binary pandas_market_calendars holidays
```

### Schema Already Exists

If you see "relation already exists" errors, the table was already created. This is safe to ignore, or drop and recreate:

```sql
DROP TABLE IF EXISTS market_calendar CASCADE;
```

Then re-run the setup script.

## ✨ What's Working Now

- ✅ Market calendar module with NYSE trading days
- ✅ Holiday detection (2024-2030)
- ✅ Market hours filtering (9:30 AM - 4:00 PM ET)
- ✅ Extended session support (pre-market, after-hours)
- ✅ TimescaleDB integration (when configured)
- ✅ Trading page market status display
- ✅ Automatic data filtering for ML training

## 🎯 Next Steps

1. **If you have TimescaleDB**: Run the schema setup and configure connection
2. **If you don't have TimescaleDB**: The system works without it using the fallback calendar
3. **Test the dashboard**: Market status will display on the trading page
4. **Monitor filtering**: Check logs for market hours filtering statistics

## 📚 Documentation

- Full setup guide: `main_production_system/data_infrastructure/TIMESCALEDB_SETUP.md`
- Market calendar code: `main_production_system/data_infrastructure/market_calendar.py`
- TimescaleDB fetcher: `main_production_system/data_infrastructure/timescale_fetcher.py`
