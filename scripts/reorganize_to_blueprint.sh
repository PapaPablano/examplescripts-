#!/bin/bash
# Reorganize project to match Blueprint Section 8.1
# CRITICAL FIX #4: Blueprint-compliant directory structure

set -e  # Exit on error

echo "╔══════════════════════════════════════════════════════════════════════╗"
echo "║        CRITICAL FIX #4: Blueprint Structure Reorganization           ║"
echo "╚══════════════════════════════════════════════════════════════════════╝"
echo ""

echo "📁 Creating Blueprint directory structure..."

# Create src/ directory (blueprint's main code location)
mkdir -p src/data
mkdir -p src/models
mkdir -p src/evaluation
mkdir -p src/api
mkdir -p src/dashboard/pages
mkdir -p src/monitoring
mkdir -p configs

echo "✅ Directory structure created"
echo ""

echo "📦 Moving files to blueprint locations..."
echo ""

# Data layer
echo "  📊 Data Layer..."
if [ -f "kaggle_inspired_dashboard/data/data_service.py" ]; then
    cp kaggle_inspired_dashboard/data/data_service.py src/data/collectors.py
    echo "    ✓ collectors.py"
fi

if [ -f "kaggle_inspired_dashboard/data/validation.py" ]; then
    cp kaggle_inspired_dashboard/data/validation.py src/data/validators.py
    echo "    ✓ validators.py"
fi

if [ -f "kaggle_inspired_dashboard/data/feature_engineering.py" ]; then
    cp kaggle_inspired_dashboard/data/feature_engineering.py src/data/feature_engineering.py
    echo "    ✓ feature_engineering.py"
fi

# Model layer
echo "  🤖 Model Layer..."
if [ -f "kaggle_inspired_dashboard/models/lightgbm_model.py" ]; then
    cp kaggle_inspired_dashboard/models/lightgbm_model.py src/models/
    echo "    ✓ lightgbm_model.py"
fi

if [ -f "kaggle_inspired_dashboard/models/train_ensemble.py" ]; then
    cp kaggle_inspired_dashboard/models/train_ensemble.py src/models/
    echo "    ✓ train_ensemble.py"
fi

if [ -f "kaggle_inspired_dashboard/models/model_service.py" ]; then
    cp kaggle_inspired_dashboard/models/model_service.py src/models/
    echo "    ✓ model_service.py"
fi

# Evaluation layer
echo "  📈 Evaluation Layer..."
if [ -f "kaggle_inspired_dashboard/evaluation/walk_forward_cv.py" ]; then
    cp kaggle_inspired_dashboard/evaluation/walk_forward_cv.py src/evaluation/backtesting.py
    echo "    ✓ backtesting.py (walk_forward_cv.py)"
fi

# API layer
echo "  🌐 API Layer..."
if [ -f "kaggle_inspired_dashboard/api/api_handler.py" ]; then
    cp kaggle_inspired_dashboard/api/api_handler.py src/api/routes.py
    echo "    ✓ routes.py (api_handler.py)"
fi

if [ -f "kaggle_inspired_dashboard/api/stock_api.py" ]; then
    cp kaggle_inspired_dashboard/api/stock_api.py src/api/main.py
    echo "    ✓ main.py (stock_api.py)"
fi

# Dashboard layer
echo "  📊 Dashboard Layer..."
if [ -f "kaggle_inspired_dashboard/app.py" ]; then
    cp kaggle_inspired_dashboard/app.py src/dashboard/app.py
    echo "    ✓ app.py"
fi

if [ -d "kaggle_inspired_dashboard/components" ]; then
    cp -r kaggle_inspired_dashboard/components/* src/dashboard/ 2>/dev/null || true
    echo "    ✓ components copied"
fi

# Monitoring layer
echo "  🔍 Monitoring Layer..."
if [ -f "kaggle_inspired_dashboard/monitoring/drift_detector.py" ]; then
    cp kaggle_inspired_dashboard/monitoring/drift_detector.py src/monitoring/
    echo "    ✓ drift_detector.py"
fi

# Configuration
echo "  ⚙️  Configuration..."
if [ -f "config/model_config.yaml" ]; then
    cp config/model_config.yaml configs/
    echo "    ✓ model_config.yaml"
fi

if [ -f "config/config.yaml" ]; then
    cp config/config.yaml configs/
    echo "    ✓ config.yaml"
fi

# Create __init__.py files
echo ""
echo "📝 Creating __init__.py files..."
touch src/__init__.py
touch src/data/__init__.py
touch src/models/__init__.py
touch src/evaluation/__init__.py
touch src/api/__init__.py
touch src/dashboard/__init__.py
touch src/monitoring/__init__.py
echo "✅ Package structure initialized"

# Create a README in src/
cat > src/README.md << 'SRCREADME'
# Source Code - Blueprint Structure

This directory follows the Blueprint Section 8.1 structure:

```
src/
├── data/              # Data layer: collectors, validators, feature engineering
├── models/            # Model layer: training, inference, ensemble
├── evaluation/        # Evaluation: backtesting, walk-forward CV, metrics
├── api/               # API layer: REST endpoints, routes
├── dashboard/         # Dashboard: Streamlit UI, pages, components
└── monitoring/        # Monitoring: drift detection, alerts
```

## Migration from kaggle_inspired_dashboard/

Files have been copied (not moved) to preserve the original structure.
The new `src/` structure is the blueprint-compliant organization.
SRCREADME

echo ""
echo "╔══════════════════════════════════════════════════════════════════════╗"
echo "║                    ✅ REORGANIZATION COMPLETE                        ║"
echo "╚══════════════════════════════════════════════════════════════════════╝"
echo ""
echo "📂 New structure created in: src/"
echo "📚 Original structure preserved in: kaggle_inspired_dashboard/"
echo ""
echo "Next steps:"
echo "  1. Review the src/ structure"
echo "  2. Update import paths in copied files"
echo "  3. Test functionality with new structure"
echo "  4. Gradually migrate to use src/ as primary"
echo ""
