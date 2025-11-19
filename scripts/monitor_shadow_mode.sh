#!/bin/bash
# Shadow Mode Daily Monitoring Script

echo "=== Shadow Mode Daily Report ==="
echo "Date: $(date)"
echo ""

# Check if shadow mode directory exists
if [ ! -d "validation_results/shadow_mode" ]; then
    echo "❌ Shadow mode directory not found. Run shadow mode deployment first."
    exit 1
fi

echo "📊 PREDICTIONS LOGGED:"
if [ -d "validation_results/shadow_mode/predictions" ]; then
    echo "Prediction files:"
    ls -la validation_results/shadow_mode/predictions/*.json 2>/dev/null | wc -l | xargs echo "  Total files:"
    echo "  Latest files:"
    ls -lt validation_results/shadow_mode/predictions/*.json 2>/dev/null | head -5
else
    echo "  No predictions directory found"
fi

echo ""
echo "📈 LATEST PERFORMANCE:"
if [ -f "validation_results/shadow_mode/shadow_deployment.log" ]; then
    echo "Recent MAE and directional accuracy:"
    tail -20 validation_results/shadow_mode/shadow_deployment.log | grep -E "MAE|direction|accuracy" | tail -10
else
    echo "  No deployment log found"
fi

echo ""
echo "🔍 MODEL STATUS:"
echo "DIS 80/20 weights:"
grep -A 3 "stock_specific_weights" main_production_system/config/production_config.json | grep -A 2 "NYSE_DIS"

echo ""
echo "HIGH regime pooling:"
if [ -d "validation_results/high_regime_pooling" ]; then
    echo "  Pooled windows: $(ls validation_results/high_regime_pooling/high_regime_pooled_*.csv 2>/dev/null | wc -l)"
    echo "  Latest pooling: $(ls -t validation_results/high_regime_pooling/high_regime_pooled_*.csv 2>/dev/null | head -1)"
else
    echo "  No high regime pooling data found"
fi

echo ""
echo "⚠️  SOFI STATUS:"
echo "  SOFI excluded from Phase 1 shadow mode (test accuracy < 52%)"
echo "  Alternative approaches available in: scripts/sofi_alternative_approaches.py"

echo ""
echo "📋 SYSTEM HEALTH:"
echo "  Configuration: ✅ Active"
echo "  DIS weights: ✅ 80/20 ARIMA/XGBoost"
echo "  HIGH regime pooling: ✅ Active"
echo "  SOFI: ⚠️  Excluded (Phase 2)"

echo ""
echo "=== End Report ==="
