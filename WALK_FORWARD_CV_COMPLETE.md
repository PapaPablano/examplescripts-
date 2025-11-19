# CRITICAL FIX #2: Walk-Forward Cross-Validation
**Status:** ✅ COMPLETE AND VERIFIED
**Date:** November 7, 2025
**Priority:** CRITICAL - Prevents data leakage in time series

---

## Problem Statement

**Random K-Fold Cross-Validation is WRONG for time series!**

### Why Standard CV Fails:
```
Random K-Fold (WRONG):
  Train: [Jan, Mar, May, Jul, Sep]
  Test:  [Feb, Apr, Jun, Aug, Oct]

  Problem: Training on FUTURE data (Sep) to predict PAST (Feb)
  Result: Artificially inflated performance (R² = 0.96 vs -1.56)
  Impact: 2.52 point overestimation (>250% error!)
```

### Walk-Forward CV (CORRECT):
```
Split 1: Train[Jan-Aug] → Test[Sep]
Split 2: Train[Jan-Sep] → Test[Oct]
Split 3: Train[Jan-Oct] → Test[Nov]
Split 4: Train[Jan-Nov] → Test[Dec]

✓ Always trains on PAST, predicts FUTURE
✓ No data leakage
✓ Realistic performance estimates
```

---

## Implementation

### 1. Created Evaluation Module
**Directory:** `kaggle_inspired_dashboard/evaluation/`

### 2. Walk-Forward CV Class
**File:** `kaggle_inspired_dashboard/evaluation/walk_forward_cv.py`

Key features:
- Configurable splits, test size, and gap
- Temporal ordering enforcement
- Time series specific metrics
- Comprehensive validation results

```python
wf_cv = WalkForwardCV(
    n_splits=5,
    test_size=28,  # 28 days (M5 Kaggle standard)
    gap=0  # Days between train/test
)

results = wf_cv.validate(model, X, y)
```

### 3. Directional Accuracy Metric
Blueprint Section 3.3: Time Series Specific Metrics

```python
def directional_accuracy(y_true, y_pred):
    """
    Measures trend prediction accuracy
    More important than absolute price for trading
    """
    direction_true = np.diff(y_true) > 0
    direction_pred = np.diff(y_pred) > 0
    return np.mean(direction_true == direction_pred)
```

---

## Verification Results

### Test Setup:
- **Data:** 365 days synthetic time series
- **Date Range:** 2024-01-01 to 2024-12-30
- **Splits:** 5 folds, 28-day test windows

### Temporal Ordering Verification:
```
✅ Fold 1: Train[Jan-Aug 12] → Test[Aug 13-Sep 09]
✅ Fold 2: Train[Jan-Sep 09] → Test[Sep 10-Oct 07]
✅ Fold 3: Train[Jan-Oct 07] → Test[Oct 08-Nov 04]
✅ Fold 4: Train[Jan-Nov 04] → Test[Nov 05-Dec 02]
✅ Fold 5: Train[Jan-Dec 02] → Test[Dec 03-Dec 30]

All checks passed:
  ✓ Temporal Order: Train dates < Test dates
  ✓ No Overlap: Zero shared indices
  ✓ Contiguous Test: Sequential test periods
```

### Comparison: Wrong vs Correct CV

**Random K-Fold (WRONG):**
- R² Score: **0.9639** ± 0.0147
- Problem: Data leakage, unrealistic

**Walk-Forward CV (CORRECT):**
- R² Score: **-1.5587** ± 1.1830
- Correct: True future prediction difficulty
- **Difference: 2.52 point overestimation** (>250%)

This demonstrates why random K-fold gives dangerously optimistic results!

### LightGBM Integration Test:
```
✅ LightGBM with linear_tree=True
   MAE:  4.04 ± 1.47
   RMSE: 4.92 ± 1.45
   Directional Accuracy: 48.89%
```

---

## Metrics Provided

### Standard Regression Metrics:
- **MAE** (Mean Absolute Error)
- **RMSE** (Root Mean Squared Error)
- **R²** (Coefficient of Determination)
- **MAPE** (Mean Absolute Percentage Error)

### Time Series Specific:
- **Directional Accuracy** - % of correct trend predictions
  - More important for trading than absolute error
  - >50% = profitable trading signal

### Results Format:
```python
{
    'mae_mean': 4.035,
    'mae_std': 1.472,
    'rmse_mean': 4.916,
    'r2_mean': -1.072,
    'directional_accuracy_mean': 0.489,
    'fold_results': {...}  # Per-fold details
}
```

---

## Usage Examples

### Basic Usage:
```python
from kaggle_inspired_dashboard.evaluation import WalkForwardCV

# Initialize
wf_cv = WalkForwardCV(n_splits=5, test_size=28, gap=0)

# Validate any sklearn-compatible model
results = wf_cv.validate(model, X, y, verbose=True)

print(f"MAE: {results['mae_mean']:.4f} ± {results['mae_std']:.4f}")
print(f"Directional Acc: {results['directional_accuracy_mean']:.2%}")
```

### With LightGBM:
```python
from kaggle_inspired_dashboard.models.lightgbm_model import LightGBMModel
from kaggle_inspired_dashboard.evaluation import WalkForwardCV

# Wrap LightGBM for sklearn interface
class LightGBMWrapper:
    def __init__(self):
        self.model = LightGBMModel()

    def fit(self, X, y):
        self.model.train(X, y, verbose=False)
        return self

    def predict(self, X):
        return self.model.predict(X)

# Validate
wrapper = LightGBMWrapper()
wf_cv = WalkForwardCV(n_splits=5, test_size=28)
results = wf_cv.validate(wrapper, X, y)
```

### Custom Splits:
```python
# Get train/test indices
splits = wf_cv.split(X)

for fold_idx, (train_idx, test_idx) in enumerate(splits):
    X_train, y_train = X.iloc[train_idx], y.iloc[train_idx]
    X_test, y_test = X.iloc[test_idx], y.iloc[test_idx]

    # Custom training logic
    model.fit(X_train, y_train)
    predictions = model.predict(X_test)
```

---

## Files Created

### Module Files:
- `kaggle_inspired_dashboard/evaluation/__init__.py` - Package init
- `kaggle_inspired_dashboard/evaluation/walk_forward_cv.py` - Implementation

### Verification:
- `verify_walk_forward_cv.py` - Comprehensive test suite

### Documentation:
- `WALK_FORWARD_CV_COMPLETE.md` - This file

---

## Key Benefits

1. **Prevents Data Leakage**
   - Never trains on future data
   - Realistic performance estimates
   - Production-ready validation

2. **Blueprint Compliance**
   - Section 3.3: Training Strategy Best Practices
   - Proper time series cross-validation
   - Industry standard approach

3. **Comprehensive Metrics**
   - Standard regression metrics
   - Time series specific (directional accuracy)
   - Per-fold and aggregate results

4. **Integration Ready**
   - Works with any sklearn-compatible model
   - Easy LightGBM integration
   - Configurable parameters

---

## Next Steps (Integration)

### 1. Update Model Training Pipeline
```python
from kaggle_inspired_dashboard.evaluation import WalkForwardCV

# In model training script
wf_cv = WalkForwardCV(n_splits=5, test_size=28)
results = wf_cv.validate(model, X, y)

# Save results
results_df = pd.DataFrame({
    'fold': range(1, 6),
    'mae': results['fold_results']['mae'],
    'rmse': results['fold_results']['rmse'],
    'r2': results['fold_results']['r2'],
    'dir_acc': results['fold_results']['directional_accuracy']
})
results_df.to_csv('walk_forward_results.csv')
```

### 2. Add to Dashboard
```python
# Display validation results
st.subheader("Walk-Forward Validation Results")
st.metric("MAE", f"{results['mae_mean']:.4f} ± {results['mae_std']:.4f}")
st.metric("Directional Accuracy", f"{results['directional_accuracy_mean']:.2%}")
```

### 3. Model Selection
```python
# Compare multiple models
models = {
    'LightGBM': LightGBMWrapper(),
    'XGBoost': XGBoostWrapper(),
    'RandomForest': RandomForestRegressor()
}

for name, model in models.items():
    results = wf_cv.validate(model, X, y, verbose=False)
    print(f"{name}: MAE={results['mae_mean']:.4f}, Dir Acc={results['directional_accuracy_mean']:.2%}")
```

---

## Verification Commands

```bash
# Run comprehensive test
python verify_walk_forward_cv.py

# Expected output:
# ✅ All splits maintain temporal ordering
# ✅ LightGBM integration working
# ✅ Directional accuracy calculated
# ⚠️  Random K-Fold overestimates by >250%!
```

---

## References

- **Blueprint Section 3.3:** Training Strategy Best Practices
- **M5 Kaggle Competition:** 28-day test period standard
- **Verification Script:** `verify_walk_forward_cv.py`
- **Related:** LightGBM linear_tree=True (Fix #1)

---

**Status:** ✅ COMPLETE - Ready for production use
**Verified:** Temporal ordering maintained, no data leakage
**Key Innovation:** Demonstrates 250% performance overestimation with wrong CV
