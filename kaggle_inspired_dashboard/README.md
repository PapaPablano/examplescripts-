# Kaggle-Inspired Trading Dashboard

**Three-Tier ML-Powered Market Analysis Platform**

Clean, modular architecture for real-time trading analytics with ensemble predictions and confidence intervals.

---

## 🏗️ Architecture

### Three-Tier Design

```
┌─────────────────────────────────────────────────────────┐
│                    PRESENTATION LAYER                    │
│          (Streamlit Dashboard + Plotly Charts)           │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ↓
┌─────────────────────────────────────────────────────────┐
│                      MODEL LAYER                         │
│        (Ensemble Predictions + Confidence Intervals)     │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ↓
┌─────────────────────────────────────────────────────────┐
│                      DATA LAYER                          │
│      (Ingestion + Preprocessing + Feature Engineering)   │
└─────────────────────────────────────────────────────────┘
```

### Directory Structure

```
kaggle_inspired_dashboard/
├── app.py                      # Main Streamlit application
├── config.py                   # Centralized configuration
├── data/
│   ├── __init__.py
│   └── data_service.py        # Data ingestion + feature engineering
├── models/
│   ├── __init__.py
│   └── model_service.py       # Ensemble predictions + CI
├── api/
│   ├── __init__.py
│   └── api_handler.py         # Orchestration layer
└── components/                 # (Future: reusable UI components)
```

---

## 🚀 Quick Start

### 1. Install Dependencies

```bash
# Ensure you're in project root
cd /Users/ericpeterson/Attention-Based\ Multi-Timeframe-Transformer

# Activate virtual environment
source .venv/bin/activate

# Install required packages (if not already installed)
pip install streamlit plotly pandas numpy yfinance scikit-learn
```

### 2. Launch Dashboard

```bash
# Run from project root
streamlit run kaggle_inspired_dashboard/app.py
```

**Dashboard URL:** http://localhost:8501

### 3. Interact

1. **Enter symbols** (e.g., `AAPL,MSFT,GOOGL`) in sidebar
2. **Select timeframe** (1d, 4h, 1h)
3. **Set lookback period** (30-365 days)
4. **Click "Analyze"** to generate predictions

---

## 📊 Features

### Data Layer (`data/data_service.py`)
- ✅ Multi-provider fallback chain (Polygon → Alpha Vantage → yfinance)
- ✅ Automatic data caching (TTL: 300s)
- ✅ Feature engineering pipeline:
  - Technical indicators (RSI, MACD, SMA, EMA)
  - Volatility measures
  - Momentum features
  - Lag features (1, 2, 3, 5, 10 periods)
- ✅ Graceful error handling

### Model Layer (`models/model_service.py`)
- ✅ Ensemble predictions with configurable weights
- ✅ XGBoost integration (uses existing trained models)
- ✅ ARIMA-GARCH placeholder (ready for integration)
- ✅ Confidence interval generation (95% default)
- ✅ Backtest metrics (MAE, RMSE, R²)

### Presentation Layer (`app.py`)
- ✅ Kaggle-inspired dark theme
- ✅ Interactive price charts with predictions
- ✅ Confidence bands visualization
- ✅ Volume overlay
- ✅ Real-time metrics (price, prediction, confidence, R²)
- ✅ Multi-symbol comparison matrix
- ✅ Responsive layout

---

## ⚙️ Configuration

Edit `config.py` to customize:

```python
# Data sources
config.data.primary_provider = "polygon"
config.data.fallback_providers = ["alpha_vantage", "yfinance"]

# Ensemble weights
config.model.ensemble_weights = {"xgboost": 0.5, "arima_garch": 0.5}

# Dashboard theme
config.dashboard.primary_color = "#20BEFF"  # Kaggle blue
```

---

## 🔧 Development Workflow

### Run Syntax Check

```bash
# From project root
.venv/bin/python3 -m py_compile kaggle_inspired_dashboard/app.py
```

### Run Tests

```bash
# Create test file first
pytest tests/test_kaggle_dashboard.py -v
```

### Format Code

```bash
# Format all files
black kaggle_inspired_dashboard/
flake8 kaggle_inspired_dashboard/ --max-line-length=100
```

---

## 🎨 Kaggle Theme Colors

| Color | Hex | Usage |
|-------|-----|-------|
| Primary Blue | `#20BEFF` | Headers, predictions |
| Secondary Blue | `#5468FF` | Accents |
| Success Green | `#00D9A5` | Positive metrics |
| Warning Orange | `#FFB020` | Alerts |
| Danger Red | `#FF6B6B` | Errors, negative |
| Background Dark | `#1E1E2E` | Main background |
| Surface Dark | `#2A2A3E` | Cards, panels |

---

## 🔌 Integration with Existing System

### Use Existing Models

The dashboard automatically loads models from your trained models:

```python
# config.py
model_dir: Path = Path("models/trained")

# Looks for:
# - models/trained/xgboost_tuned_model.pkl
# - core/volatility_models/es_conditional_arima_garch.py (future)
```

### Use Existing Data Providers

Leverages your existing data infrastructure:

```python
# Falls back to existing providers from:
# - src/option_analysis/data_providers.py
# - core/data_providers/futures_data_handler.py
```

---

## 📈 Metrics Explained

| Metric | Description | Good Value |
|--------|-------------|------------|
| **MAE** | Mean Absolute Error - avg prediction error | < $5 for stocks |
| **RMSE** | Root Mean Squared Error - penalizes large errors | < $10 |
| **R²** | Coefficient of determination - model fit | > 0.7 |
| **Confidence** | Prediction reliability (0-1) | > 0.6 |

---

## 🐛 Troubleshooting

### Import Errors

```bash
# Add project to PYTHONPATH
export PYTHONPATH="/Users/ericpeterson/Attention-Based Multi-Timeframe-Transformer:$PYTHONPATH"
```

### Data Fetch Fails

- Check API keys in environment variables:
  ```bash
  export POLYGON_API_KEY="your_key"
  export ALPHA_VANTAGE_KEY="your_key"
  ```
- Dashboard automatically falls back to yfinance (no key required)

### Model Not Found

- Ensure `models/trained/xgboost_tuned_model.pkl` exists
- Dashboard gracefully falls back to baseline predictions

---

## 🚧 Roadmap

- [ ] WebSocket real-time updates
- [ ] Prophet model integration
- [ ] ARIMA-GARCH ensemble member
- [ ] Advanced charting (SuperTrend AI overlay)
- [ ] Alert system
- [ ] Portfolio tracking
- [ ] Options analytics integration

---

## 📝 Development Rules

This dashboard follows **VS Code Development Rules** (`.vscode/rules.md`):

1. ✅ No CLI editing - VS Code only
2. ✅ Black formatter + Flake8 linter
3. ✅ Incremental development with tests
4. ✅ GitLens for version control
5. ✅ Streamlit extension for preview

---

## 🎯 Next Steps

1. **Test with real data:**
   ```bash
   streamlit run kaggle_inspired_dashboard/app.py
   ```

2. **Compare with original dashboard:**
   - Original: `main_production_system/dashboard/pages/trading_page.py`
   - New: `kaggle_inspired_dashboard/app.py`

3. **Iterate on design:**
   - Add your favorite features
   - Customize theme colors
   - Integrate existing SuperTrend AI

4. **Merge when ready:**
   ```bash
   git add kaggle_inspired_dashboard/
   git commit -m "feat: Add Kaggle-inspired dashboard (three-tier arch)"
   git checkout main
   git merge kaggle-inspired-dash
   ```

---

**Built with ❤️ on branch:** `kaggle-inspired-dash`
**Architecture:** Three-tier (Data → Model → Presentation)
**Theme:** Kaggle-inspired dark mode
**Status:** ✅ MVP Complete - Ready for testing
