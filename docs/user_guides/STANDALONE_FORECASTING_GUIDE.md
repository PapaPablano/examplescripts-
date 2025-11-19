# Standalone Forecasting Scripts - User Guide

**Last Updated**: October 28, 2025  
**Version**: 1.0  
**Status**: Production Ready

---

## Table of Contents

1. [Overview](#overview)
2. [Quick Start](#quick-start)
3. [ARIMA-GARCH Forecasting](#arima-garch-forecasting)
4. [Hybrid Ensemble Forecasting](#hybrid-ensemble-forecasting)
5. [Complete Workflow Examples](#complete-workflow-examples)
6. [Advanced Usage](#advanced-usage)
7. [Troubleshooting](#troubleshooting)
8. [Best Practices](#best-practices)

---

## Overview

The standalone forecasting scripts provide command-line interfaces to the production forecasting system. They wrap the existing `src/option_analysis/forecasting.py` and `main_production_system/core/hybrid_ensemble.py` functionality with user-friendly CLI tools.

### **Two Scripts Available**:

1. **`core/arima_garch_forecast.py`** - Statistical time series forecasting
   - ARIMA model for mean/trend prediction
   - GARCH model for volatility forecasting
   - Confidence intervals
   - Trading signals

2. **`core/hybrid_ensemble_forecast.py`** - Combined ML + Statistical forecasting
   - Weighted ensemble (ML + ARIMA-GARCH)
   - Agreement-based confidence scoring
   - Enhanced trading signals
   - Position sizing recommendations

### **When to Use Each**:

| Scenario | Use | Why |
|----------|-----|-----|
| **Quick baseline forecast** | ARIMA-GARCH | Fast, interpretable, no ML needed |
| **Volatility analysis** | ARIMA-GARCH | Provides volatility estimates |
| **Best accuracy** | Hybrid Ensemble | Combines strengths of both models |
| **Trending markets** | Hybrid Ensemble (70/30) | Leverage ML strength |
| **Ranging markets** | Hybrid Ensemble (50/50) | Balanced approach |
| **Risk-adjusted trading** | Hybrid Ensemble | Position sizing included |

---

## Quick Start

### **Installation Requirements**

```bash
cd "/Users/ericpeterson/Attention-Based Multi-Timeframe-Transformer"

# Ensure you have required packages
pip install pandas numpy statsmodels arch matplotlib
```

### **5-Minute Example**

```bash
# Step 1: Generate ARIMA-GARCH forecast
python core/arima_garch_forecast.py \
    data/raw/data_NYSE_TSM_2y_1h.csv \
    --symbol TSM --forecast-days 5 --plot

# Output: TSM_arima_garch_forecast_*.csv and .png

# Step 2: Get ML forecast (use existing or run forecasting platform)
cd main_production_system/forecasting_platform
python forecast_dashboard.py TSM

# Step 3: Combine with hybrid ensemble
cd ../..
python core/hybrid_ensemble_forecast.py \
    --ml-forecast data/forecasts/TSM_ml_forecast.csv \
    --arima-forecast TSM_arima_garch_forecast_*.csv \
    --symbol TSM --plot

# Output: TSM_hybrid_ensemble_forecast_*.csv and .png
```

---

## ARIMA-GARCH Forecasting

### **Basic Usage**

```bash
python core/arima_garch_forecast.py <data_file> --symbol <SYMBOL> [options]
```

### **Required Arguments**

- `data_file`: Path to CSV file with price data
- `--symbol`: Stock symbol (e.g., TSM, CRWD, AAPL)

### **Optional Arguments**

| Argument | Default | Description |
|----------|---------|-------------|
| `--forecast-days` | 5 | Number of days to forecast |
| `--arima-order` | 1,1,1 | ARIMA (p,d,q) order |
| `--garch-order` | 1,1 | GARCH (p,q) order |
| `--distribution` | studentst | Error distribution (normal/studentst) |
| `--volatility` | GARCH | Volatility model (GARCH/EGARCH/FIGARCH) |
| `--price-col` | close | Price column name |
| `--date-col` | timestamp | Date column name |
| `--output` | auto | Output CSV file path |
| `--plot` | False | Generate visualization |
| `--no-save` | False | Don't save CSV output |

### **Example 1: Basic 5-Day Forecast**

```bash
python core/arima_garch_forecast.py \
    data/raw/CRWD_daily.csv \
    --symbol CRWD \
    --forecast-days 5
```

**Output**:
```
Loading data from data/raw/CRWD_daily.csv
Loaded 500 price points
Date range: 2023-01-01 to 2024-12-31
Price range: $45.23 to $78.91

Fitting ARIMA-GARCH model for CRWD
✓ Model fitted successfully
  ARIMA order: (1, 1, 1)
  GARCH order: (1, 1)

Generating 5-day forecast...

Forecast Summary:
  Current Price: $67.50
  5-Day Forecast: $68.75
  Expected Change: +1.85%
  Trading Signal: HOLD (strength: 0.50)
  95% Confidence Range: $65.20 - $72.30

✓ Forecast saved to: CRWD_arima_garch_forecast_20251028_120000.csv
```

### **Example 2: Custom ARIMA-GARCH Orders**

```bash
python core/arima_garch_forecast.py \
    data/raw/data_NYSE_TSM_2y_1h.csv \
    --symbol TSM \
    --arima-order 2,1,2 \
    --garch-order 1,1 \
    --forecast-days 10 \
    --plot
```

### **Example 3: High-Volatility Stock (EGARCH)**

```bash
python core/arima_garch_forecast.py \
    data/raw/crypto_prices.csv \
    --symbol BTC \
    --volatility EGARCH \
    --distribution studentst \
    --forecast-days 7
```

### **Understanding Output CSV**

The ARIMA-GARCH forecast CSV contains:

| Column | Description |
|--------|-------------|
| `date` | Forecast date/period |
| `forecasted_price` | Point forecast |
| `lower_95` | Lower 95% confidence bound |
| `upper_95` | Upper 95% confidence bound |
| `expected_return_%` | Expected return percentage |
| `volatility_%` | Forecasted volatility |
| `signal` | Trading signal (BUY/SELL/HOLD) |
| `signal_strength` | Signal strength (0-1) |
| `symbol` | Stock symbol |
| `forecast_generated` | Timestamp |

---

## Hybrid Ensemble Forecasting

### **Basic Usage**

```bash
python core/hybrid_ensemble_forecast.py \
    --ml-forecast <ml_file> \
    --arima-forecast <arima_file> \
    --symbol <SYMBOL> [options]
```

### **Required Arguments**

- `--ml-forecast`: Path to ML forecast CSV (from Wave Analogy or XGBoost)
- `--arima-forecast`: Path to ARIMA-GARCH forecast CSV
- `--symbol`: Stock symbol

### **Optional Arguments**

| Argument | Default | Description |
|----------|---------|-------------|
| `--weights` | 0.6,0.4 | Ensemble weights (ML,ARIMA) |
| `--confidence` | 0.7 | High-confidence threshold |
| `--output` | auto | Output CSV file path |
| `--plot` | False | Generate visualization |
| `--no-save` | False | Don't save CSV output |

### **Example 1: Standard Hybrid Ensemble (60/40)**

```bash
python core/hybrid_ensemble_forecast.py \
    --ml-forecast data/forecasts/TSM_wave_forecast.csv \
    --arima-forecast TSM_arima_garch_forecast_20251028_120000.csv \
    --symbol TSM \
    --plot
```

**Output**:
```
Loading ML forecast from data/forecasts/TSM_wave_forecast.csv
Found 5 ML forecast points

Loading ARIMA forecast from TSM_arima_garch_forecast_20251028_120000.csv
Found 5 ARIMA forecast points

Generating Hybrid Ensemble Forecast for TSM

Ensemble Forecast Summary:
  Forecast Horizon: 5 periods
  Average Confidence: 78%
  High Confidence Signals: 3
  Signal Distribution:
    STRONG BUY: 2
    BUY: 1
    HOLD: 2
  ML-ARIMA Correlation: 0.856

✓ Ensemble forecast saved to: TSM_hybrid_ensemble_forecast_20251028_120500.csv
✓ Plot saved to: TSM_hybrid_ensemble_forecast_20251028_120500.png
```

### **Example 2: ML-Heavy Ensemble for Trending Markets (70/30)**

```bash
python core/hybrid_ensemble_forecast.py \
    --ml-forecast wave_predictions.csv \
    --arima-forecast arima_predictions.csv \
    --symbol CRWD \
    --weights 0.7,0.3 \
    --confidence 0.8
```

**Use when**: Strong trend detected, ML model performing well (>55% accuracy)

### **Example 3: Balanced Ensemble for Ranging Markets (50/50)**

```bash
python core/hybrid_ensemble_forecast.py \
    --ml-forecast ml_pred.csv \
    --arima-forecast arima_pred.csv \
    --symbol SPY \
    --weights 0.5,0.5 \
    --confidence 0.75
```

**Use when**: Low trend, sideways market, uncertain conditions

### **Understanding Output CSV**

The hybrid ensemble forecast CSV contains:

| Column | Description |
|--------|-------------|
| `date` | Forecast date/period |
| `ml_forecast` | ML model prediction |
| `arima_forecast` | ARIMA-GARCH prediction |
| `ensemble_forecast` | Weighted ensemble prediction |
| `confidence_score` | Model agreement (0-1) |
| `signal` | Trading signal (STRONG BUY/BUY/HOLD/SELL/STRONG SELL) |
| `signal_strength` | Adjusted signal strength |
| `position_size` | Recommended position (-1 to 1) |
| `ml_weight` | ML weight used |
| `arima_weight` | ARIMA weight used |
| `symbol` | Stock symbol |
| `forecast_generated` | Timestamp |

---

## Complete Workflow Examples

### **Workflow 1: TSM 5-Day Forecast (Production)**

```bash
#!/bin/bash
# Complete TSM forecast workflow

SYMBOL="TSM"
FORECAST_DAYS=5
DATE=$(date +%Y%m%d_%H%M%S)

echo "Starting complete forecast workflow for $SYMBOL"

# Step 1: Generate ARIMA-GARCH baseline
echo "[1/3] Generating ARIMA-GARCH forecast..."
python core/arima_garch_forecast.py \
    data/raw/data_NYSE_${SYMBOL}_2y_1h.csv \
    --symbol $SYMBOL \
    --forecast-days $FORECAST_DAYS \
    --output arima_${SYMBOL}_${DATE}.csv

# Step 2: Generate ML forecast
echo "[2/3] Generating ML forecast..."
cd main_production_system/forecasting_platform
python streamlined_forecaster.py $SYMBOL --horizon $FORECAST_DAYS --export ml_${SYMBOL}_${DATE}.csv
cd ../..

# Step 3: Combine with hybrid ensemble
echo "[3/3] Creating hybrid ensemble..."
python core/hybrid_ensemble_forecast.py \
    --ml-forecast ml_${SYMBOL}_${DATE}.csv \
    --arima-forecast arima_${SYMBOL}_${DATE}.csv \
    --symbol $SYMBOL \
    --weights 0.6,0.4 \
    --plot

echo "✓ Complete forecast workflow finished!"
```

### **Workflow 2: Multi-Symbol Batch Forecasting**

```bash
#!/bin/bash
# Batch forecast multiple symbols

SYMBOLS=("TSM" "CRWD" "AAPL" "MSFT")

for SYMBOL in "${SYMBOLS[@]}"; do
    echo "Processing $SYMBOL..."
    
    # ARIMA-GARCH
    python core/arima_garch_forecast.py \
        data/raw/${SYMBOL}_prices.csv \
        --symbol $SYMBOL \
        --forecast-days 5 \
        --output forecasts/${SYMBOL}_arima.csv
    
    echo "$SYMBOL complete."
done

echo "Batch forecasting complete!"
```

### **Workflow 3: Daily Production Forecast Script**

```bash
#!/bin/bash
# Daily automated forecast generation
# Save as: scripts/daily_forecast.sh
# Run with: cron at 6:00 AM daily

DATE=$(date +%Y-%m-%d)
LOG_DIR="logs/forecasts"
mkdir -p $LOG_DIR

SYMBOLS=("TSM" "SPY" "QQQ")

for SYMBOL in "${SYMBOLS[@]}"; do
    echo "[$DATE] Forecasting $SYMBOL" >> $LOG_DIR/daily.log
    
    python core/arima_garch_forecast.py \
        data/raw/${SYMBOL}_latest.csv \
        --symbol $SYMBOL \
        --forecast-days 5 \
        --output data/forecasts/${SYMBOL}_forecast_${DATE}.csv \
        2>&1 | tee -a $LOG_DIR/${SYMBOL}_${DATE}.log
done

echo "[$DATE] Daily forecasting complete" >> $LOG_DIR/daily.log
```

---

## Advanced Usage

### **Customizing ARIMA Orders**

Choose ARIMA order (p,d,q) based on time series characteristics:

| Market Condition | Recommended ARIMA Order | Reason |
|------------------|------------------------|--------|
| **Trending** | (2,1,2) | Captures trend and momentum |
| **Mean-reverting** | (1,1,1) | Standard, works well |
| **High volatility** | (1,1,2) | Extra MA terms for noise |
| **Seasonal** | (1,1,1) with seasonal | Weekly/monthly patterns |

### **Customizing GARCH Orders**

| Market Condition | Recommended GARCH | Model Type |
|------------------|-------------------|------------|
| **Normal volatility** | (1,1) | Standard GARCH |
| **Volatility clustering** | (1,1) EGARCH | Captures asymmetry |
| **Crypto/high vol** | (2,2) EGARCH | More complex dynamics |
| **Low volatility** | (1,0) ARCH | Simpler model |

### **Optimizing Ensemble Weights**

**Rule of thumb**:

```python
# Calculate optimal weights based on recent performance
ml_accuracy = 0.58  # 58% directional accuracy
arima_accuracy = 0.52  # 52% directional accuracy

# Weight proportional to accuracy
total_acc = ml_accuracy + arima_accuracy
ml_weight = ml_accuracy / total_acc  # 0.53
arima_weight = arima_accuracy / total_acc  # 0.47

# Use: --weights 0.53,0.47
```

**Market regime adjustments**:

```bash
# TRENDING regime (ML excels)
--weights 0.70,0.30

# RANGING regime (ARIMA-GARCH reliable)
--weights 0.50,0.50

# HIGH VOLATILITY regime (GARCH important)
--weights 0.40,0.60
```

### **Interpreting Confidence Scores**

| Confidence | Interpretation | Action |
|------------|----------------|--------|
| **0.9-1.0** | Very high agreement | Full position size |
| **0.8-0.9** | High agreement | 80% position size |
| **0.7-0.8** | Good agreement | 60% position size |
| **0.5-0.7** | Moderate agreement | 40% position size |
| **0.3-0.5** | Low agreement | Reduce to 20% or hold |
| **<0.3** | Disagreement | Stay out |

---

## Troubleshooting

### **Common Issues**

#### **Issue 1: "Module not found" errors**

```bash
# Solution: Ensure you're in project root
cd "/Users/ericpeterson/Attention-Based Multi-Timeframe-Transformer"

# Or add to PYTHONPATH
export PYTHONPATH="${PYTHONPATH}:/Users/ericpeterson/Attention-Based Multi-Timeframe-Transformer"
```

#### **Issue 2: "Column not found" in data**

```bash
# Solution: Specify column names explicitly
python core/arima_garch_forecast.py data.csv \
    --symbol TSM \
    --price-col Close \
    --date-col Date
```

#### **Issue 3: ARIMA convergence warnings**

```bash
# Solution: Try simpler order or more data
python core/arima_garch_forecast.py data.csv \
    --symbol TSM \
    --arima-order 1,1,1  # Simplify
```

#### **Issue 4: Forecasts don't align in ensemble**

```bash
# The script automatically aligns forecasts
# But ensure both CSV files have consistent formats:
# - Same number of periods OR
# - Script will use minimum length
```

#### **Issue 5: Poor forecast quality**

**Check**:
1. Sufficient historical data (500+ points recommended)
2. Data quality (no gaps, outliers handled)
3. Appropriate model orders for your data
4. Market regime (trending vs ranging)

---

## Best Practices

### **Data Preparation**

1. **Minimum data requirements**:
   - At least 500 price points for ARIMA-GARCH
   - More data = better volatility estimates
   - Remove gaps (weekends, holidays)

2. **Data quality checks**:
   ```bash
   # Check for missing values
   python -c "import pandas as pd; df = pd.read_csv('data.csv'); print(df.isnull().sum())"
   
   # Check for outliers
   python -c "import pandas as pd; df = pd.read_csv('data.csv'); print(df['close'].describe())"
   ```

3. **Preprocessing**:
   ```bash
   # Use existing data processor
   python main_production_system/core/data_processor.py \
       --input raw_data.csv \
       --output clean_data.csv
   ```

### **Model Selection**

1. **Start simple**: Use default (1,1,1) ARIMA and (1,1) GARCH
2. **Test stationarity**: Script reports ADF test automatically
3. **Monitor information criteria**: Lower AIC/BIC = better fit
4. **Validate with walk-forward**: Use `validation/run_walk_forward_validation.py`

### **Ensemble Strategy**

1. **Default weights (60/40)**: Good starting point
2. **Adjust by market regime**: 
   - Trending → More ML weight
   - Ranging → More ARIMA weight
3. **Trust confidence scores**: High confidence = stronger position
4. **Monitor correlation**: ML-ARIMA correlation <0.5 = model disagreement

### **Production Deployment**

1. **Automate daily forecasts**:
   ```bash
   # Add to crontab
   0 6 * * * cd /path/to/project && ./scripts/daily_forecast.sh
   ```

2. **Log all forecasts**:
   ```bash
   python core/arima_garch_forecast.py data.csv --symbol TSM \
       2>&1 | tee logs/forecast_$(date +%Y%m%d).log
   ```

3. **Archive forecasts**:
   ```bash
   # Organize by date
   mkdir -p data/forecasts/$(date +%Y/%m)
   mv *_forecast_*.csv data/forecasts/$(date +%Y/%m)/
   ```

4. **Monitor performance**:
   ```bash
   # Use accuracy tracker
   python main_production_system/forecasting_platform/forecast_accuracy_tracker.py \
       --forecasts data/forecasts/ \
       --actuals data/raw/
   ```

### **Performance Optimization**

1. **Parallel processing**:
   ```bash
   # Forecast multiple symbols in parallel
   python core/arima_garch_forecast.py data1.csv --symbol TSM &
   python core/arima_garch_forecast.py data2.csv --symbol CRWD &
   wait
   ```

2. **Cache results**:
   ```bash
   # Save intermediate results
   mkdir -p cache/arima_models
   # Models automatically cached in production system
   ```

3. **Batch mode**:
   ```python
   # Create batch_forecast.py wrapper for multiple symbols
   # See Workflow 2 example above
   ```

---

## Integration with Production System

These standalone scripts complement the main production system:

### **Production Dashboard Integration**

```bash
# Run production dashboard (includes forecasting)
cd main_production_system
./start_production.sh

# Use standalone scripts for:
# - CLI automation
# - Batch processing
# - Custom workflows
# - Research and experimentation
```

### **When to Use Standalone vs Dashboard**

| Use Case | Tool | Why |
|----------|------|-----|
| **Quick CLI forecast** | Standalone scripts | Fast, scriptable |
| **Interactive exploration** | Production dashboard | Visual, real-time |
| **Batch processing** | Standalone scripts | Automation |
| **Daily monitoring** | Production dashboard | Comprehensive view |
| **Research** | Standalone scripts | Flexibility |
| **Production trading** | Production dashboard | Full features |

---

## Related Documentation

- **[ENHANCED_FORECASTING_COMPLETE.md](../technical/ENHANCED_FORECASTING_COMPLETE.md)** - Technical details
- **[FORECASTING_PLATFORM_GUIDE.md](../../main_production_system/forecasting_platform/FORECASTING_PLATFORM_GUIDE.md)** - Production platform guide
- **[README.md](../../README.md)** - Main project documentation
- **[src/option_analysis/forecasting.py](../../src/option_analysis/forecasting.py)** - Core forecasting library

---

## Support

For issues or questions:
1. Check [Troubleshooting](#troubleshooting) section
2. Review production system logs: `main_production_system/logs/`
3. Run with `--help` flag for detailed CLI options
4. Check data quality and format requirements

---

**End of Guide** | [Back to Top](#standalone-forecasting-scripts---user-guide)
