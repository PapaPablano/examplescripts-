#!/bin/bash
# Integration Script: Copy proven components to Kaggle dashboard
# Option B: Full Integration

set -e  # Exit on error

echo "🔧 Starting Full Integration..."

# Project root
PROJECT_ROOT="/Users/ericpeterson/Attention-Based Multi-Timeframe-Transformer"
KAGGLE_DIR="$PROJECT_ROOT/kaggle_inspired_dashboard"

cd "$PROJECT_ROOT"

# 1. Copy API keys
echo "📋 Step 1/5: Copying API keys..."
if [ -f ".env" ]; then
    cp .env "$KAGGLE_DIR/.env"
    echo "✅ API keys copied"
else
    echo "⚠️  No .env file found - will use yfinance fallback"
fi

# 2. Copy trained models
echo "📦 Step 2/5: Copying trained models..."
mkdir -p "$KAGGLE_DIR/models/trained"
mkdir -p "$KAGGLE_DIR/models/regime_specific"

# Copy main XGBoost models
if [ -f "main_production_system/models/xgboost_advanced_directional_model.pkl" ]; then
    cp main_production_system/models/xgboost_advanced_directional_model.pkl \
       "$KAGGLE_DIR/models/trained/xgboost_model.pkl"
    echo "✅ Main XGBoost model copied"
fi

# Copy regime-specific models
if [ -d "main_production_system/models/regime_specific" ]; then
    cp main_production_system/models/regime_specific/*.pkl \
       "$KAGGLE_DIR/models/regime_specific/" 2>/dev/null || true
    echo "✅ Regime-specific models copied"
fi

# 3. Copy data providers
echo "🌐 Step 3/5: Integrating data providers..."
mkdir -p "$KAGGLE_DIR/data/providers"
cp src/option_analysis/data_providers.py "$KAGGLE_DIR/data/providers/"
echo "✅ Data providers integrated"

# 4. Copy custom trading features
echo "📊 Step 4/5: Integrating custom features..."
cp main_production_system/custom_trading_features.py "$KAGGLE_DIR/pipelines/legacy_features.py"
echo "✅ Custom features integrated"

# 5. Copy SuperTrend AI (if exists)
echo "🤖 Step 5/5: Integrating SuperTrend AI..."
if [ -f "main_production_system/core/supertrend_ai.py" ]; then
    mkdir -p "$KAGGLE_DIR/pipelines/core"
    cp main_production_system/core/supertrend_ai.py "$KAGGLE_DIR/pipelines/core/"
    echo "✅ SuperTrend AI integrated"
fi

# Summary
echo ""
echo "✅ ============================================"
echo "✅ Integration Complete!"
echo "✅ ============================================"
echo ""
echo "📁 Files copied:"
ls -lh "$KAGGLE_DIR/.env" 2>/dev/null || echo "   ⚠️  .env (not found)"
echo "   ✓ models/trained/ ($(ls $KAGGLE_DIR/models/trained/ 2>/dev/null | wc -l | tr -d ' ') files)"
echo "   ✓ data/providers/data_providers.py"
echo "   ✓ pipelines/legacy_features.py"
echo ""
echo "🚀 Next steps:"
echo "   1. Update data_service.py to use data_providers"
echo "   2. Update model_service.py to load trained models"
echo "   3. Test with: streamlit run kaggle_inspired_dashboard/app.py --server.port=8502"
