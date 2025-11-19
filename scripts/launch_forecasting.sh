#!/bin/bash

# Launch Standalone Forecasting Dashboard
# This avoids model loading issues by running the forecasting platform independently

echo "🌊 Launching Live Forecasting Platform..."
echo "=========================================="
echo ""
echo "This dashboard provides:"
echo "  • Multi-timeframe directional forecasting"
echo "  • Wave analogy strategy with regime detection"
echo "  • Real-time confidence scoring"
echo "  • Beautiful interactive UI"
echo ""
echo "Opening dashboard in your browser..."
echo "Press Ctrl+C to stop the dashboard"
echo ""

# Launch the standalone forecasting dashboard
streamlit run launch_forecasting_dashboard.py --server.port 8502 --server.headless true

