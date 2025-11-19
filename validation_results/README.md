# Validation Results Directory

This directory contains all walk-forward validation results for the ML Analysis Platform.

## Directory Structure

```
validation_results/
├── runs/                        # Individual validation run JSON files
│   ├── CRWD_20250123_143022_validation.json
│   ├── CLSK_20250123_150315_validation.json
│   └── ...
├── history/                     # Aggregated validation history
│   ├── validation_history.csv  # All runs in CSV format
│   └── validation_summary.json # Latest summary
├── charts/                      # Future: PNG chart exports
│   └── ...
└── README.md                    # This file
```

## What is Stored Here

### Individual Runs (`runs/`)
- Complete JSON files for each validation run
- Contains all metrics, window results, and metadata
- Format: `{TICKER}_{TIMESTAMP}_validation.json`

### History (`history/`)
- **validation_history.csv**: Aggregated CSV with all runs
- **validation_summary.json**: Latest validation summary
- Easy to load in pandas for analysis

### Charts (`charts/`)
- Future: PNG exports of validation charts
- MAE trends, regime breakdowns, etc.

## How Results Are Generated

Results are automatically saved when you:
1. Run `python scripts/test_walk_forward_validation.py`
2. Call `validator.validate_ensemble()` with `save_results=True`
3. Use production monitoring with walk-forward validation enabled

## Accessing Results

### Load Historical Results

```python
from main_production_system.core.walk_forward_validation import WalkForwardValidator

validator = WalkForwardValidator()
history_df = validator.load_historical_results()

# Filter by ticker
crwd_history = history_df[history_df['ticker'] == 'CRWD']
```

### Load Latest Summary

```python
import json
from pathlib import Path

summary_path = Path('validation_results/history/validation_summary.json')
with open(summary_path, 'r') as f:
    summary = json.load(f)
```

### Browse Individual Runs

```python
import json
from pathlib import Path

# Get latest CRWD run
runs_dir = Path('validation_results/runs')
crwd_runs = sorted(runs_dir.glob('CRWD_*.json'))

if crwd_runs:
    latest = crwd_runs[-1]
    with open(latest, 'r') as f:
        run_data = json.load(f)
```

## Analysis Examples

### Trend Analysis
```python
# Load history
history_df = validator.load_historical_results('CRWD')

# Plot MAE trend over time
import matplotlib.pyplot as plt
plt.plot(history_df['timestamp'], history_df['mean_mae'])
plt.xlabel('Date')
plt.ylabel('Mean MAE')
plt.title('CRWD Validation MAE Trend')
plt.show()
```

### Regime Comparison
```python
# Compare stable vs volatile regimes
crwd_history = history_df[history_df['ticker'] == 'CRWD']

stable_mae = crwd_history['mean_mae'][crwd_history['stable_windows'] > crwd_history['volatile_windows']]
volatile_mae = crwd_history['mean_mae'][crwd_history['volatile_windows'] > crwd_history['stable_windows']]

print(f"Stable Regime MAE: {stable_mae.mean():.2f}")
print(f"Volatile Regime MAE: {volatile_mae.mean():.2f}")
```

## Backup Recommendations

This directory should be backed up regularly:
- Contains historical validation metrics
- Important for tracking model performance over time
- Needed for debugging performance issues

## Cleanup

Old results are kept indefinitely by default. To clean up:
- Remove files older than X days from `runs/`
- Archive old results to separate directory
- Keep `history/` files for long-term analysis

## Related Documentation

- [WALK_FORWARD_VALIDATION_GUIDE.md](../WALK_FORWARD_VALIDATION_GUIDE.md) - Complete usage guide
- [Documentation.md](../Documentation.md) - Main documentation index
