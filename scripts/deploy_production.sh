#!/bin/bash
# Production Deployment & Monitoring Script
# Orchestrates deployment of hybrid ensemble system and continuous monitoring

set -e

echo "╔════════════════════════════════════════════════════════════════════╗"
echo "║        HYBRID ENSEMBLE PRODUCTION DEPLOYMENT & MONITORING          ║"
echo "╚════════════════════════════════════════════════════════════════════╝"
echo ""

# Configuration
PROJECT_DIR="${1:-.}"
ENV_DIR="${PROJECT_DIR}/.venv"
PYTHON="${ENV_DIR}/bin/python"

# Check environment
echo "✓ Checking environment..."
if [ ! -f "${PYTHON}" ]; then
    echo "✗ Virtual environment not found at ${ENV_DIR}"
    exit 1
fi

echo "✓ Using Python: ${PYTHON}"
echo ""

# Step 1: Validate models and data
echo "════════════════════════════════════════════════════════════════════"
echo "STEP 1: Deployment Validation"
echo "════════════════════════════════════════════════════════════════════"
cd "${PROJECT_DIR}"

if [ ! -f "xgboost_tuned_model.pkl" ]; then
    echo "✗ XGBoost model not found. Running training..."
    if [ -f "CRWD_engineered.csv" ]; then
        ${PYTHON} xgboost_tuning.py CRWD_engineered.csv
    else
        echo "✗ Training data not available"
        exit 1
    fi
fi

echo ""

# Step 2: Deploy to production
echo "════════════════════════════════════════════════════════════════════"
echo "STEP 2: Deploy to Production"
echo "════════════════════════════════════════════════════════════════════"
${PYTHON} production_deployment.py

echo ""

# Step 3: Run initial monitoring
echo "════════════════════════════════════════════════════════════════════"
echo "STEP 3: Initialize Monitoring"
echo "════════════════════════════════════════════════════════════════════"
${PYTHON} production_monitoring.py

echo ""

# Step 4: Test inference system
echo "════════════════════════════════════════════════════════════════════"
echo "STEP 4: Test Inference System"
echo "════════════════════════════════════════════════════════════════════"
${PYTHON} production_inference.py

echo ""

# Step 5: Summary
echo "════════════════════════════════════════════════════════════════════"
echo "DEPLOYMENT COMPLETE"
echo "════════════════════════════════════════════════════════════════════"
echo ""
echo "✅ Hybrid ensemble system deployed to production!"
echo ""
echo "Key Deployments:"
echo "  • Models: production_deployment/models/"
echo "  • Config: production_deployment/config/"
echo "  • Logs: production_deployment/logs/"
echo "  • Monitoring: monitoring_reports/"
echo ""
echo "Next Steps:"
echo "  1. Monitor performance: tail -f monitoring_reports/monitoring_report*.txt"
echo "  2. Check metrics: cat monitoring_reports/metrics_history.csv"
echo "  3. View alerts: cat monitoring_reports/alerts_log.json"
echo ""
echo "For continuous monitoring, run in background:"
echo "  python production_monitoring.py &"
echo ""
echo "For production API, use:"
echo "  python production_inference.py"
echo ""
