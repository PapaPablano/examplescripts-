# Plotly Subplot Error Fix

## Problem
The dashboard was crashing with a Plotly error:
```
Exception: In order to reference traces by row and column, you must first use plotly.tools.make_subplots to create the figure with a subplot grid.
```

## Root Cause
The issue was in the `create_enhanced_chart` function in `scripts/dashboard_app.py`. The code was trying to use `row=1, col=1` parameters in `fig.update_xaxes()` even when the figure was created as a simple `go.Figure()` (not a subplot).

When `num_rows == 1`, the function creates a simple figure:
```python
fig = go.Figure() if num_rows == 1 else make_subplots(...)
```

But then it was trying to update x-axes with row/col parameters:
```python
fig.update_xaxes(..., row=1, col=1)  # ❌ Invalid for simple figures
```

## Solution
Added conditional logic to handle both simple figures and subplot figures:

```python
# Add range selector buttons
if num_rows == 1:
    # Simple figure - no row/col parameters needed
    fig.update_xaxes(rangeselector=dict(...))
else:
    # Subplot figure - use row/col parameters
    fig.update_xaxes(rangeselector=dict(...), row=1, col=1)
```

## Files Modified
- `scripts/dashboard_app.py` - Fixed the `update_xaxes` call in `create_enhanced_chart` function

## Status
✅ **RESOLVED** - Dashboard now runs without Plotly errors
