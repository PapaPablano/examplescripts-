#!/bin/bash
# ============================================================================
# ML STOCK ANALYSIS - COMPLETE TESTING SUITE
# SuperTrend K-Means Integration Validation
# ============================================================================

echo "╔════════════════════════════════════════════════════════╗"
echo "║  ML STOCK ANALYSIS - COMPLETE TESTING SUITE            ║"
echo "║  SuperTrend K-Means Integration Validation             ║"
echo "╚════════════════════════════════════════════════════════╝"
echo ""

# Track overall status
OVERALL_STATUS=0

# ============================================================================
# PHASE 1: Unit Testing
# ============================================================================
echo "📊 PHASE 1: Unit Testing"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
python3 scripts/test_supertrend_integration.py
PHASE1_STATUS=$?
if [ $PHASE1_STATUS -eq 0 ]; then 
    echo "✅ PHASE 1 PASSED"
else 
    echo "❌ PHASE 1 FAILED"
    OVERALL_STATUS=1
fi
echo ""

# ============================================================================
# PHASE 3: Algorithm Backtesting
# ============================================================================
echo "📈 PHASE 3: Algorithm Backtesting"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
python3 scripts/production_backtest.py
PHASE3_STATUS=$?
if [ $PHASE3_STATUS -eq 0 ]; then 
    echo "✅ PHASE 3 PASSED"
else 
    echo "❌ PHASE 3 FAILED"
    OVERALL_STATUS=1
fi
echo ""

# ============================================================================
# PHASE 4: Multi-Symbol Testing
# ============================================================================
echo "🔄 PHASE 4: Multi-Symbol Testing"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
python3 scripts/multi_symbol_backtest.py
PHASE4_STATUS=$?
if [ $PHASE4_STATUS -eq 0 ]; then 
    echo "✅ PHASE 4 PASSED"
else 
    echo "❌ PHASE 4 FAILED"
    OVERALL_STATUS=1
fi
echo ""

# ============================================================================
# PHASE 5: Stress Testing
# ============================================================================
echo "⚡ PHASE 5: Stress Testing"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
python3 scripts/stress_test.py
PHASE5_STATUS=$?
if [ $PHASE5_STATUS -eq 0 ]; then 
    echo "✅ PHASE 5 PASSED"
else 
    echo "❌ PHASE 5 FAILED"
    OVERALL_STATUS=1
fi
echo ""

# ============================================================================
# PHASE 6: Parameter Sensitivity
# ============================================================================
echo "🔧 PHASE 6: Parameter Sensitivity"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
python3 scripts/parameter_sensitivity.py
PHASE6_STATUS=$?
if [ $PHASE6_STATUS -eq 0 ]; then 
    echo "✅ PHASE 6 PASSED"
else 
    echo "❌ PHASE 6 FAILED"
    OVERALL_STATUS=1
fi
echo ""

# ============================================================================
# FINAL SUMMARY
# ============================================================================
echo "╔════════════════════════════════════════════════════════╗"
if [ $OVERALL_STATUS -eq 0 ]; then
    echo "║  ✅ ALL AUTOMATED TESTS PASSED                         ║"
    echo "║                                                         ║"
    echo "║  Next Step: Run Phase 2 Dashboard Manual Tests        ║"
    echo "║  Command: streamlit run main_production_system/main_app.py ║"
else
    echo "║  ❌ SOME TESTS FAILED                                  ║"
    echo "║                                                         ║"
    echo "║  Review errors above and fix issues before proceeding   ║"
fi
echo "╚════════════════════════════════════════════════════════╝"
echo ""

# Exit with overall status
exit $OVERALL_STATUS

