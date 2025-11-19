#!/bin/bash

# Launch script for the ML Analysis Platform Dashboard
# This script sets the correct PYTHONPATH to avoid import issues

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Set the correct PYTHONPATH to include the src directory
export PYTHONPATH="$SCRIPT_DIR/src:$PYTHONPATH"

# Change to the project directory
cd "$SCRIPT_DIR"

# Launch the dashboard with streamlit
echo "🚀 Launching ML Analysis Platform Dashboard..."
echo "📁 Project directory: $SCRIPT_DIR"
echo "🐍 Python path: $PYTHONPATH"
echo ""

# Run the dashboard
streamlit run scripts/dashboard_app.py "$@"
