#!/bin/bash
# Launch Dashboard with Correct Environment
# Created: October 28, 2025

# Get the directory where this script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# Set up Python path
export PYTHONPATH="${PYTHONPATH}:${SCRIPT_DIR}:${SCRIPT_DIR}/core:${SCRIPT_DIR}/main_production_system"

# Print environment info
echo "=========================================="
echo "🚀 Launching Forecast Dashboard"
echo "=========================================="
echo "Project Root: ${SCRIPT_DIR}"
echo "PYTHONPATH: ${PYTHONPATH}"
echo ""

# Check if symbol provided
if [ -z "$1" ]; then
    echo "Usage: ./launch_dashboard.sh SYMBOL [--refresh SECONDS]"
    echo ""
    echo "Examples:"
    echo "  ./launch_dashboard.sh TSM"
    echo "  ./launch_dashboard.sh SPY --refresh 60"
    echo ""
    exit 1
fi

SYMBOL=$1
shift  # Remove first argument (symbol)

# Launch dashboard
echo "Starting dashboard for ${SYMBOL}..."
echo ""

cd "${SCRIPT_DIR}/main_production_system/forecasting_platform"
python3 forecast_dashboard.py "${SYMBOL}" "$@"
