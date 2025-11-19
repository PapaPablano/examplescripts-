# ML Analysis Platform - KDJ Enhanced Production System

A production-ready machine learning platform for financial market analysis and prediction, featuring KDJ-enhanced XGBoost models with hybrid ensemble forecasting.

## 🚀 Quick Start

### Production System (Recommended)
```bash
cd main_production_system
./start_production.sh
# Opens dashboard at http://localhost:8501
```

### Live Forecasting Platform
```bash
# Terminal Dashboard (Quick forecasts)
cd main_production_system/forecasting_platform
python3 forecast_dashboard.py TSM

# Smart Workflow Dashboard (Full UI)
cd main_production_system
streamlit run dashboard/main_dashboard.py
# Navigate to "🌊 Live Forecasting" tab
```

### Legacy Development System (Archived)
All previous version files are preserved in `archive_v1_legacy/` for reference.

## 📊 Key Features

### ✅ KDJ-Enhanced XGBoost
- **31 features** including 5 KDJ (Stochastic) technical indicators
- **2-3% improvement** over baseline models
- **Data leakage prevention** with proper time-series validation

### ✅ Hybrid Ensemble System
- **XGBoost + ARIMA-GARCH** combination (60/40 weighting)
- **Confidence scoring** based on model agreement
- **Directional signals** (UP/DOWN/NEUTRAL) for trading

### ✅ Production Monitoring
- **Real-time performance tracking** with drift detection
- **6 alert types** for model degradation
- **Automated health assessments** and reporting

### ✅ Interactive Dashboard
- **Streamlit web interface** for live predictions
- **Feature importance analysis** with KDJ breakdown
- **Performance monitoring** with real-time charts

### ✅ Live Forecasting Platform
- **Multi-timeframe directional forecasting** with wave analogy strategy
- **Regime-aware confidence scoring** (TRENDING/RANGING/HIGH_VOL)
- **Real-time terminal dashboard** with beautiful output
- **Smart Workflow Dashboard integration** with interactive UI
- **Alert system** for high confidence signals
- **Accuracy tracking** and performance reporting

---

## 📚 Legacy Development Documentation (Archived)

The following is the original development documentation, preserved for reference. **For production use, see the main_production_system/ directory above.**

## Project Goals
- Standardize and validate data ingestion for options datasets.
- Assemble multi-timeframe price slices (10d, 90d, 1y, 3y, 5y) across 30m/1h/4h/1d closes for downstream features.
- Engineer stable, forward-only features and compute option Greeks.
- Train and evaluate gradient boosted tree models for pricing and risk metrics.
- Generate ARIMA-GARCH forecasts alongside machine learning predictions.
- Provide a Streamlit dashboard for interactive visualization of model outputs.
- Automate ARIMA-GARCH model selection with stationarity checks, diagnostics, and walk-forward validation.

## Project Structure
- `src/option_analysis/`: Core source code for configuration, data fetching, caching, leakage prevention, feature engineering, modeling, and pipeline orchestration.
- `tests/`: Automated tests.
- `data/`: Default location for input data files.

## Getting Started
1. Create a virtual environment.
2. Install dependencies:
   ```bash
   pip install -e .[test]
   ```
3. Run the test suite:
   ```bash
   pytest
   ```

## Multi-Timeframe Data Collection
Use `TimeframeCollector` to construct close-price slices for the standard durations and frequencies:

```python
import pandas as pd
from option_analysis.data_collection import TimeframeCollector

frame = pd.read_parquet("data/options_raw.parquet")
collector = TimeframeCollector(datetime_col="timestamp", close_col="close")

views = collector.collect(frame)
# Example: 90-day window sampled hourly
ninety_day_hourly = views["90d"]["1h"]
```

Each `views[timeframe][frequency]` entry is a DataFrame with the timestamp column and resampled close ready for feature pipelines.

## End-to-End Pipeline
The pipeline orchestrates fetching, leakage checks, feature engineering, and model training:

```python
from datetime import datetime
import pandas as pd

from option_analysis.cache import InMemoryCacheBackend
from option_analysis.config import AppConfig
from option_analysis.data_collection import TimeframeCollector
from option_analysis.data_fetching import HistoricalDataFetcher
from option_analysis.data_leakage_prevention import DataLeakagePrevention
from option_analysis.data_providers import StaticDataProvider
from option_analysis.forecasting import ARIMAGARCHForecaster
from option_analysis.feature_engineering import FeatureEngineer
from option_analysis.modeling import ModelTrainer
from option_analysis.pipeline import OptionPipeline

raw_prices = pd.read_parquet("data/options_raw.parquet")
provider = StaticDataProvider(frame=raw_prices)
fetcher = HistoricalDataFetcher(provider=provider, cache=InMemoryCacheBackend())

pipeline = OptionPipeline(
    config=AppConfig(),
    fetcher=fetcher,
    collector=TimeframeCollector(),
    leakage=DataLeakagePrevention(timestamp_col="timestamp", target_col="target"),
    engineer=FeatureEngineer(steps=[]),
    trainer=ModelTrainer(params={"n_estimators": 50}, target_col="target"),
    forecaster=ARIMAGARCHForecaster(
        arima_order=(1, 1, 1),
        garch_order=(1, 0, 1),
        volatility="EGARCH",
        distribution="studentst",
    ),
    forecast_horizon=10,
)

result = pipeline.run(
    symbol="SPY",
    start=datetime(2024, 1, 1),
    end=datetime(2024, 6, 1),
    interval="30min",
)

print(result["metrics"])
predictions = result["predictions"]
forecast = result["forecast"]
```

The return value includes model metrics, leakage diagnostics, and a prediction DataFrame containing timestamps, targets, and predictions.
When a forecaster is provided, a forecast DataFrame with mean return and volatility estimates is also returned.

## Live Market Data
To work with live market data, supply an Alpha Vantage API key and instantiate the `AlphaVantageProvider`:

```python
from option_analysis.data_providers import AlphaVantageProvider

provider = AlphaVantageProvider(api_key="YOUR_ALPHA_VANTAGE_KEY")
fetcher = HistoricalDataFetcher(provider=provider, cache=InMemoryCacheBackend(), min_rows=100, min_span_days=30)
```

You can alternatively set the `ALPHA_VANTAGE_API_KEY` environment variable and omit the `api_key` argument.

## Launch Script
Run the synthetic launch flow to validate the pipeline wiring without external data:

```bash
python scripts/launch_pipeline.py            # Standard mode (XGBoost trainer)
python scripts/launch_pipeline.py --debug    # Includes leakage report and sample predictions
python scripts/launch_pipeline.py --trainer xgboost  # Attempt XGBoost training (falls back if unavailable)
python scripts/launch_pipeline.py --trainer baseline  # Compare against the constant-mean baseline
python scripts/launch_pipeline.py --no-forecast       # Disable ARIMA-GARCH forecasting preview
python scripts/launch_pipeline.py --forecast-horizon 5
python scripts/launch_pipeline.py --csv-path path/to/prices.csv  # Use a manually curated dataset
```

To remove overnight/weekend gaps before running the optimizer or launch script, preprocess the CRWD dataset:

```bash
python preprocess_crwd_data.py --overwrite
# Outputs CRWD_daily.csv, CRWD_trading_hours.csv, CRWD_business_days.csv
```

The production EGARCH forecaster is calibrated on the daily aggregate (`CRWD_daily.csv`). Pass this file to the launch script for validation runs:

```bash
python scripts/launch_pipeline.py --debug --csv-path CRWD_daily.csv
```

## Streamlit Dashboard
Launch the interactive dashboard to explore live or synthetic data, view leakage diagnostics, and chart forecasts:

```bash
streamlit run scripts/dashboard_app.py
```

The sidebar lets you toggle between the built-in synthetic feed and Alpha Vantage. Provide an `ALPHA_VANTAGE_API_KEY` env var (or enter it in the UI) for live data. Predictions, leakage checks, and ARIMA-GARCH forecasts render directly within the app.

You can also store the credential in `.streamlit/secrets.toml` so the dashboard loads it automatically:

```toml
[default]
ALPHA_VANTAGE_API_KEY = "your_api_key_here"
```

## Production Deployment: Hybrid Ensemble System

### Overview
The hybrid ensemble combines:
1. **ARIMA-GARCH baseline** - Validated time-series model capturing linear trends and volatility clustering
2. **XGBoost ML model** - Tuned with 5 KDJ technical indicators for non-linear pattern recognition
3. **Weighted ensemble** - Optimized 50/50 combination for improved directional accuracy (+20-30% vs ARIMA alone)

### Quick Deployment
Deploy the hybrid ensemble system in one command:

```bash
# Automated deployment with validation and monitoring
bash deploy_production.sh

# Or manually:
python production_deployment.py      # Deploy & validate
python production_monitoring.py      # Monitor performance
python production_inference.py       # Test inference API
```

### Deployment Artifacts
After deployment, find:

```
production_deployment/
├── config/
│   └── deployment_config_v1.0-kdj-enhanced-*.json    # Configuration with versioning
├── models/
│   ├── xgboost_model_latest.pkl                       # Latest model (symlink)
│   └── xgboost_model_v1.0-kdj-enhanced-*.pkl         # Versioned model
└── logs/
    └── deployment_summary_*.txt                       # Deployment validation report

monitoring_reports/
├── metrics_history.csv                                # Historical performance metrics
├── alerts_log.json                                    # Alert history
└── monitoring_report_*.txt                            # Latest monitoring report
```

### Production Inference API

Use the inference system to make predictions:

```python
from pathlib import Path
from production_inference import HybridEnsembleInference
import numpy as np

# Initialize ensemble
inference = HybridEnsembleInference(
    xgboost_model_path=Path("xgboost_tuned_model.pkl"),
    monitoring_enabled=True,
)

# Generate prediction with KDJ features (31 total: 26 base + 5 KDJ)
features = np.random.randn(1, 31)
prediction = inference.predict(
    ticker="CRWD",
    features=features,
    data_path=Path("CRWD_daily.csv"),
)

print(f"Forecast: {prediction.ensemble_forecast:.4f}")
print(f"Signal: {prediction.directional_signal}")
print(f"Confidence: {prediction.ensemble_confidence:.1%}")
print(f"Components: XGBoost={prediction.xgboost_forecast:.4f}, "
      f"ARIMA={prediction.arima_forecast}")

# Export for REST API
api_data = inference.export_predictions_for_api([prediction])
```

### Continuous Monitoring

The system provides real-time performance monitoring:

```python
from production_monitoring import ProductionMonitoringSystem

monitor = ProductionMonitoringSystem()

# Record metrics from backtests or live predictions
monitor.record_metrics(
    mae=15.0,
    rmse=19.0,
    mape=2.5,
    directional_accuracy=0.58,
    arima_mae=17.5,
    prediction_latency_ms=50,
    model_drift_detected=False,
)

# Generate report
print(monitor.generate_monitoring_report())

# Export for dashboards/APIs
dashboard_data = monitor.export_metrics_for_dashboard()
```

### Alert Thresholds

Monitoring automatically alerts on:

| Alert | Threshold | Action |
|-------|-----------|--------|
| MAE Degradation | >15% | Investigate model performance |
| RMSE Degradation | >15% | Check for data distribution shift |
| Low Directional Accuracy | <50% | Review feature engineering |
| Ensemble Improvement | <5% | Verify model combination weights |
| Model Drift | KS test p<0.05 | Consider retraining |
| Prediction Latency | >100ms | Optimize inference pipeline |

### Retraining Pipeline

When monitoring indicates degradation:

```bash
# Create new engineered features with fresh data
python -c "
import pandas as pd
from src.option_analysis.data_leakage_prevention import DataLeakagePrevention

data = pd.read_csv('CRWD_daily.csv')
dlp = DataLeakagePrevention()
features = dlp.create_forward_only_features(data)
features['target'] = data['close'].shift(-1)
features.dropna().to_csv('CRWD_engineered_fresh.csv', index=False)
"

# Retrain XGBoost with new data
python xgboost_tuning.py CRWD_engineered_fresh.csv

# Redeploy
python production_deployment.py
```

### KDJ Technical Indicators

The XGBoost model automatically includes:

- **kdj_k**: Stochastic K-line (period=9, smooth=3) - momentum oscillator
- **kdj_d**: D-line (smooth of K) - signal line
- **kdj_j**: J-line (3*K - 2*D) - sensitivity to divergence
- **j_minus_d**: Divergence signal (J - D) - rate of change
- **j_position_relative_d**: J's position relative to D - trend confirmation

These indicators improve directional accuracy by capturing market regime changes.

### Performance Expectations

Based on CRWD backtest:

| Metric | ARIMA | XGBoost | Ensemble |
|--------|-------|---------|----------|
| MAE | 17.5 | 11.7 | 11.7 |
| RMSE | - | 15.1 | 15.1 |
| MAPE | - | 2.58% | 2.58% |
| Directional Accuracy | ~45% | ~58% | ~60-65% |
| Turning Points | Good | Better | Best |

### Troubleshooting

**Issue: Model drift detected**
```bash
# Check recent performance
tail monitoring_reports/metrics_history.csv

# Review alerts
cat monitoring_reports/alerts_log.json

# Investigate feature distribution
python validate_kdj_features.py
```

**Issue: High prediction latency**
```bash
# Profile inference time
python production_inference.py  # Check latency_ms in output

# Optimize by batching
predictions = inference.batch_predict(ticker, features_list)
```

**Issue: Low directional accuracy**
```bash
# Review ensemble weights
cat production_deployment/config/deployment_config_*.json

# Check for model drift
python production_monitoring.py

# Retrain with fresh data
bash deploy_production.sh
```

When running locally outside Streamlit, export the variable instead:

```bash
export ALPHA_VANTAGE_API_KEY="your_api_key_here"
```

## Forecast Optimization Workflow

The forecasting stack now implements the comprehensive optimization framework:

- **Preparation**: log-return transformation plus ADF/KPSS/Phillips–Perron stationarity checks with automatic differencing suggestions. Stationarity decisions prioritize ADF/PP agreement with a majority-vote fallback to handle occasional KPSS disagreements observed in practice.
- **Model search**: prioritized ARIMA–GARCH grids refined by ACF/PACF heuristics, ranked via AIC/BIC and parameter significance.
- **Diagnostics**: Ljung–Box, ARCH-LM, Jarque–Bera, and per-parameter p-values recorded for every candidate.
- **Walk-forward validation**: expanding/rolling window evaluation reporting RMSE, MAE, MAPE, R², and directional accuracy.
- **Dashboards**: the Streamlit app surfaces best-model details, diagnostic tables, candidate rankings, and recent walk-forward predictions.

When supplying a custom CSV, include `timestamp` (ISO-8601 or epoch seconds), OHLC, and `volume` columns. The loader normalizes common casing (`Time`, `Open`, `Volume`, etc.) and automatically filters out sparse engineered signals so thin intraday histories remain viable.

The ARIMA-GARCH forecaster now scales returns to percentage points before fitting, ensuring stable optimizer behaviour and rescales forecasts back to decimal returns for downstream consumers.

## XGBoost Tuning Workflow

Hyperparameter optimisation for the XGBoost regressor is orchestrated through a collection of CLI utilities:

- `xgboost_baseline.py`: evaluates existing predictions and stores baseline metrics in `baseline_metrics.csv` for later comparison.
- `xgboost_tuning.py`: runs a two-phase grid search using `TimeSeriesSplit`, logs every experiment to `xgboost_experiments.csv`, trains the final model, and persists `xgboost_tuned_model.pkl` alongside the best parameter snapshot (`best_params.json`).
- `analyze_tuning_results.py`: generates `tuning_progress.png` and prints the top-performing experiments for rapid inspection.
- `deploy_tuned_model.py`: loads the tuned model artefact and writes `production_xgboost_config.json` containing the champion hyperparameters and validation metrics.

Each script exposes helpful CLI arguments—run with `-h` for details. The tuning workflow expects an engineered dataset sorted by time with columns `timestamp`, `target`, and numeric features. Baseline metrics should be captured before tuning to simplify improvement reporting.

## Docker Execution
```bash
docker build -t option-analysis-platform .
docker run --rm option-analysis-platform
```
