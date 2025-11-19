# Phase 3: Access Points

## 🌐 Service Access URLs

| Service | URL | Status | Purpose |
|---------|-----|--------|---------|
| **Dashboard** | http://localhost:8501 | ✅ Running | Main Streamlit UI |
| **MLflow** | http://localhost:5001 | ✅ Running | Experiment tracking |
| **Logs** | `streamlit.log`, `mlflow_server.log` | ✅ Available | Application logs |

> **Note**: MLflow is running on port **5001** instead of 5000 (macOS uses 5000 for AirPlay/ControlCenter)

## 📊 Quick Access Commands

### Open Services in Browser
```bash
# Open Dashboard
open http://localhost:8501

# Open MLflow UI
open http://localhost:5001
```

### Check Service Status
```bash
# Check if services are running
ps aux | grep -E "streamlit|mlflow" | grep -v grep

# Test connectivity
curl -s http://localhost:8501/
curl -s http://localhost:5001/health
```

### View Logs
```bash
# Tail Streamlit logs
tail -f streamlit.log

# Tail MLflow logs
tail -f mlflow_server.log

# View recent entries
tail -50 streamlit.log
tail -50 mlflow_server.log
```

## 🚀 Production Deployment Steps

### 1. Verify Environment
```bash
# Activate environment
source .venv/bin/activate

# Verify packages
python -c "import mlflow, tensorflow, streamlit; print('✅ All packages OK')"
```

### 2. Run Tests
```bash
# Quick smoke test
python -m pytest tests/test_dashboard_smoke.py -q

# Full test suite
python -m pytest tests/ -v --tb=short
```

### 3. Start Services
```bash
# MLflow (Terminal 1)
mlflow server \
  --backend-store-uri sqlite:///mlflow.db \
  --default-artifact-root ./mlruns \
  --host 0.0.0.0 \
  --port 5001

# Dashboard (Terminal 2)
streamlit run kaggle_inspired_dashboard/app.py \
  --server.port=8501 \
  --logger.level=info \
  --client.showErrorDetails=true
```

### 4. Optional: Train Models
```bash
# Run ensemble training
python -m kaggle_inspired_dashboard.models.train_ensemble \
  --symbol AAPL \
  --days 365 \
  --test-size 0.2
```

## 🔧 Troubleshooting

### Port Already in Use
```bash
# Check what's using a port
lsof -i :8501  # For Streamlit
lsof -i :5001  # For MLflow

# Kill process if needed
kill -9 <PID>
```

### Service Not Responding
```bash
# Restart Streamlit
pkill -f streamlit
streamlit run kaggle_inspired_dashboard/app.py --server.port=8501

# Restart MLflow
pkill -f mlflow
mlflow server --backend-store-uri sqlite:///mlflow.db --port 5001
```

### Check Logs for Errors
```bash
# Search for errors
grep -i error streamlit.log
grep -i error mlflow_server.log

# Search for warnings
grep -i warn streamlit.log
```

## 📝 Current Deployment Status

**Date**: November 7, 2025

### Services Running:
- ✅ Streamlit Dashboard (PID: 24342) - http://localhost:8501
- ✅ MLflow Server (PID: 22878) - http://localhost:5001

### Test Results:
- ✅ 101 tests passing
- ✅ All production packages verified
- ✅ Dashboard smoke tests passing

### Ready for:
- Interactive trading analysis
- Model training and tracking
- Real-time predictions
- Performance monitoring

---
*Generated automatically during deployment verification*
