#!/bin/bash
#
# Dashboard Launcher with Live Log Monitoring
# Always kills existing dashboards and starts fresh with live logs
#

set -e

cd "$(dirname "$0")"

echo "╔════════════════════════════════════════════════════════════════════════╗"
echo "║              🚀 STARTING DASHBOARD WITH LIVE MONITORING                ║"
echo "╚════════════════════════════════════════════════════════════════════════╝"
echo ""

# Step 1: Kill existing Streamlit processes
echo "🔄 Killing existing Streamlit processes..."
pkill -9 -f "streamlit run" 2>/dev/null || true
sleep 2
echo "✅ Cleanup complete"
echo ""

# Step 2: Start fresh dashboard in background
echo "🚀 Starting new dashboard..."
LOG_FILE="streamlit_live.log"
nohup .venv/bin/streamlit run kaggle_inspired_dashboard/app.py \
    --server.port=8501 \
    --logger.level=info \
    > "$LOG_FILE" 2>&1 &

DASHBOARD_PID=$!
echo "✅ Dashboard started (PID: $DASHBOARD_PID)"
echo ""

# Step 3: Wait for dashboard to be ready
echo "⏳ Waiting for dashboard to initialize..."
sleep 4

# Step 4: Verify it's running
if lsof -i :8501 2>/dev/null | grep -q LISTEN; then
    echo "✅ Dashboard is listening on port 8501"
    echo ""
    echo "╔════════════════════════════════════════════════════════════════════════╗"
    echo "║                    ✅ DASHBOARD READY                                  ║"
    echo "╚════════════════════════════════════════════════════════════════════════╝"
    echo ""
    echo "📊 ACCESS:"
    echo "   Local:   http://localhost:8501"
    echo "   Network: http://192.168.1.200:8501"
    echo ""
    echo "📝 LOGS:"
    echo "   File:    $LOG_FILE"
    echo "   Monitor: tail -f $LOG_FILE"
    echo ""
    echo "🎬 STARTING LIVE LOG MONITOR..."
    echo "═══════════════════════════════════════════════════════════════════════"
    echo ""

    # Step 5: Start live monitoring (this will run until Ctrl+C)
    tail -f "$LOG_FILE"
else
    echo "❌ Dashboard failed to start"
    echo "Check logs: cat $LOG_FILE"
    exit 1
fi
