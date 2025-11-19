#!/bin/bash
set -euo pipefail

PROJECT_ROOT="/Users/ericpeterson/Attention-Based Multi-Timeframe-Transformer"
cd "$PROJECT_ROOT"
export PYTHONPATH="$PROJECT_ROOT:${PYTHONPATH:-}"

echo "🌊 Launching Wave Trading System…"
exec streamlit run main_production_system/dashboard/app.py "$@"




