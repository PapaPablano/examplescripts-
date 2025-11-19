# Walk-Forward Validation Guide

**Last Updated:** January 23, 2025  
**Version:** 1.0  
**Status:** Production-Ready

---

## Table of Contents

1. [Overview](#overview)
2. [What is Walk-Forward Validation?](#what-is-walk-forward-validation)
3. [Quick Start](#quick-start)
4. [Usage Examples](#usage-examples)
5. [Storage Structure](#storage-structure)
6. [Interpreting Results](#interpreting-results)
7. [Integration with Production](#integration-with-production)
8. [Configuration](#configuration)
9. [Troubleshooting](#troubleshooting)

---

## Overview

The Walk-Forward Validation system provides **comprehensive rolling-window cross-validation** for the Hybrid Ensemble model, testing performance across multiple time windows and market regimes. All results are **persistently stored** in `validation_results/` for historical analysis and dashboard integration.

### Key Features

- ✅ **Multiple validation windows** - Not just one test set
- ✅ **Expanding or rolling windows** - Flexible training strategies
- ✅ **Comprehensive metrics** - MAE, RMSE, MAPE, directional accuracy
- ✅ **Volatility regime detection** - STABLE vs HIGH_VOLATILITY markets
- ✅ **Persistent storage** - All results saved for analysis
- ✅ **Production integration** - Automated weekly validation
- ✅ **Multi-regime backtesting** - Test across different market conditions

---

## What is Walk-Forward Validation?

Traditional validation uses a single train/test split. **Walk-forward validation** tests performance across **multiple windows** by:

1. Training on initial period (e.g., first 200 days)
2. Testing on next period (e.g., days 201-215)
3. Expanding/rolling window forward
4. Repeating for multiple test windows

This provides:
- **Robust performance estimates** across different market conditions
- **Early warning** of model degradation
- **Regime-specific insights** (stable vs volatile markets)
- **Realistic backtesting** that doesn't look ahead

---

## Quick Start

### Basic Usage

```python
from main_production_system.core.walk_forward_validation import WalkForwardValidator
import pandas as pd

# Load your data
df = pd.read_csv('CRWD_daily.csv')

# Initialize validator
validator = WalkForwardValidator(
    initial_train_size=200,  # Initial training period
    test_size=15,            # Test window size
    step_size=5,             # Step forward each iteration
    window_type='expanding'  # Growing training set
)

# Run validation (results automatically saved)
summary = validator.validate_ensemble(df, ticker='CRWD')

# Print results
print(f"Mean MAE: {summary.mean_mae:.2f}")
print(f"Directional Accuracy: {summary.mean_directional_accuracy:.1f}%")
print(f"Stable Windows: {summary.stable_windows}")
print(f"Volatile Windows: {summary.volatile_windows}")
```

### Run Test Script

```bash
# Run comprehensive test suite
python scripts/test_walk_forward_validation.py
```

---

## Usage Examples

### Example 1: Single Ticker Validation

```python
from pathlib import Path
from main_production_system.core.walk_forward_validation import WalkForwardValidator
import pandas as pd

# Load data
df = pd.read_csv('CRWD_daily.csv')
df['timestamp'] = pd.to_datetime(df['timestamp'])
df = df.sort_values('timestamp').reset_index(drop=True)

# Run validation
validator = WalkForwardValidator(
    initial_train_size=200,
    test_size=15,
    step_size=5
)

summary = validator.validate_ensemble(df, ticker='CRWD')

# Access results
print(f"Total Windows: {summary.total_windows}")
print(f"Best Window: #{summary.best_window['window']}")
print(f"Worst Window: #{summary.worst_window['window']}")
```

### Example 2: Multi-Ticker Backtesting

```python
# Test across multiple tickers
tickers = ['CRWD', 'CLSK']
data_sources = {
    'CRWD': pd.read_csv('CRWD_daily.csv'),
    'CLSK': pd.read_csv('CLSK_daily.csv')
}

# Run backtest
comparison = validator.backtest_across_regimes(tickers, data_sources)

# Compare results
print(comparison[['ticker', 'mean_mae', 'mean_directional_accuracy']])
```

### Example 3: Load Historical Results

```python
# Load validation history
history_df = validator.load_historical_results()

# Filter by ticker
crwd_history = history_df[history_df['ticker'] == 'CRWD']

# Analyze trends
print(f"Number of CRWD validations: {len(crwd_history)}")
print(f"Best MAE: {crwd_history['mean_mae'].min():.2f}")
print(f"Recent trend: {crwd_history['mean_mae'].tail(3).mean():.2f}")
```

### Example 4: Production Integration

```python
from main_production_system.monitoring.production_monitor import ProductionMonitor

# Initialize monitor
monitor = ProductionMonitor()

# Run weekly validation (call on Mondays)
if datetime.now().weekday() == 0:
    results = monitor.run_walk_forward_validation(df, ticker='CRWD')
    
    if results:
        print(f"Validation complete: MAE={results['mean_mae']:.2f}")
```

---

## Storage Structure

All validation results are automatically saved to:

```
validation_results/
├── runs/
│   ├── CRWD_20250123_143022_validation.json
│   ├── CLSK_20250123_150315_validation.json
│   └── ...
├── history/
│   ├── validation_history.csv  # All runs aggregated
│   └── validation_summary.json  # Latest summary
└── charts/
    └── (future: PNG charts)
```

### JSON Format (Individual Runs)

```json
{
  "ticker": "CRWD",
  "timestamp": "2025-01-23T14:30:22",
  "total_windows": 28,
  "mean_mae": 12.34,
  "std_mae": 2.15,
  "mean_rmse": 15.67,
  "mean_directional_accuracy": 58.3,
  "stable_windows": 18,
  "volatile_windows": 10,
  "best_window": {
    "window": 7,
    "mae": 8.45
  },
  "worst_window": {
    "window": 15,
    "mae": 18.67
  },
  "window_results": [...]
}
```

### CSV Format (Aggregated History)

```csv
ticker,timestamp,total_windows,mean_mae,std_mae,mean_rmse,mean_directional_accuracy,...
CRWD,2025-01-23T14:30:22,28,12.34,2.15,15.67,58.3,18,10,8.45,18.67
```

---

## Interpreting Results

### Key Metrics

| Metric | Description | Good Value |
|--------|-------------|-----------|
| **Mean MAE** | Average absolute error | < 15 (depends on price level) |
| **Directional Accuracy** | % correct direction predictions | > 55% |
| **Stable Windows** | Number of stable market periods | Varies |
| **Volatile Windows** | Number of volatile market periods | Varies |
| **Best Window MAE** | Best-performing window | Close to Mean MAE |
| **Worst Window MAE** | Worst-performing window | < 2x Mean MAE |

### What to Look For

#### ✅ Good Results
- Mean MAE consistent across windows (low std)
- Directional accuracy > 55%
- Best and worst windows not far apart
- Good performance in both stable and volatile regimes

#### ⚠️ Warning Signs
- Mean MAE > 15% increase from baseline
- Directional accuracy < 50%
- Large gap between best and worst windows
- Poor performance in one regime type

#### 🚨 Action Required
- Mean MAE degradation > 20%
- Multiple consecutive poor windows
- Systematically wrong direction predictions
- Complete failure in one regime type

---

## Integration with Production

### Automated Weekly Validation

Add to your production monitoring:

```python
from datetime import datetime

# In your monitoring loop
if datetime.now().weekday() == 0:  # Monday
    monitor.schedule_weekly_validation(data, ticker='CRWD', ensemble=ensemble)
```

### Alerting on Degradation

The system automatically alerts if:
- Mean MAE increases > 15% from baseline
- Directional accuracy drops below threshold
- Model drift detected (data distribution shifts)

### Dashboard Integration

Validation results can be loaded in the dashboard:

```python
# Load latest results
history_df = validator.load_historical_results('CRWD')

# Display in dashboard
st.dataframe(history_df.tail(10))
```

---

## Configuration

Configure walk-forward validation in `production_config.json`:

```json
{
  "walk_forward_validation": {
    "enabled": true,
    "storage_path": "validation_results",
    "initial_train_size": 200,
    "test_size": 15,
    "step_size": 5,
    "window_type": "expanding",
    "schedule": "weekly",
    "alert_threshold_mae_increase": 15.0
  }
}
```

### Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `initial_train_size` | Initial training window size | 200 |
| `test_size` | Test window size | 15 |
| `step_size` | Forward step per iteration | 5 |
| `window_type` | 'expanding' or 'rolling' | 'expanding' |
| `alert_threshold_mae_increase` | Alert if MAE increases by this % | 15.0 |

### Window Types

**Expanding Windows:**
- Training set grows over time
- Uses all historical data
- Better for data-limited scenarios

**Rolling Windows:**
- Fixed training set size
- Drops old data
- Better for regime changes

---

## Troubleshooting

### Error: "Not enough data"

**Problem:** Need at least `initial_train_size + test_size` data points.

**Solution:**
```python
# Reduce parameters
validator = WalkForwardValidator(
    initial_train_size=50,  # Reduced
    test_size=10,
    step_size=3
)
```

### Error: "ARIMA-GARCH forecast failed"

**Problem:** Time series modeling failed for a window.

**Solution:** 
- System automatically falls back to simple forecast
- Check data quality (missing values, outliers)
- Review logs for specific ARIMA errors

### No validation history found

**Problem:** First run - no history exists yet.

**Solution:** This is normal. History is created on first run.

### High MAE in all windows

**Possible Causes:**
1. Data quality issues (missing values, outliers)
2. Model not trained on similar data
3. Market regime significantly changed
4. Need model retraining

**Actions:**
- Check data quality
- Review model training data
- Consider retraining with recent data
- Adjust model parameters

---

## Best Practices

1. **Run validation regularly** - Weekly or monthly
2. **Compare across periods** - Track trends over time
3. **Monitor both regimes** - Stable and volatile performance
4. **Set realistic thresholds** - Adjust alert thresholds based on your needs
5. **Keep validation history** - Don't delete old results
6. **Review degradation alerts** - Investigate performance drops
7. **Use for retraining decisions** - Retrain when validation degrades

---

## Advanced Usage

### Custom Window Sizes

```python
# Smaller windows for more frequent testing
validator = WalkForwardValidator(
    initial_train_size=100,
    test_size=10,
    step_size=3
)
```

### Rolling Windows

```python
# Fixed window size (drops old data)
validator = WalkForwardValidator(
    window_type='rolling',  # vs 'expanding'
    initial_train_size=200
)
```

### Custom Storage Path

```python
# Store results in custom location
validator = WalkForwardValidator(
    storage_path=Path('custom_validation_results')
)
```

---

## References

- "Model Validation Techniques for Time Series" - Towards Data Science
- "Walk-Forward Analysis" - QuantStart
- Production System: `main_production_system/core/walk_forward_validation.py`

---

**Last Updated:** January 23, 2025  
**Maintained By:** ML Platform Team  
**Status:** Production-Ready ✅
