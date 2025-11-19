#!/bin/bash
# Enhanced ML Analysis Platform - Production Startup Script

echo "Starting Enhanced ML Analysis Platform..."

# Set environment variables
export PYTHONPATH="${PYTHONPATH}:$(pwd)/main_production_system"
export ML_PLATFORM_ENV="production"

# Create necessary directories
mkdir -p monitoring_reports
mkdir -p logs
mkdir -p validation_results/runs
mkdir -p validation_results/history

# Start the enhanced production monitor
echo "Starting Enhanced Production Monitor..."
python3 main_production_system/monitoring/enhanced_production_monitor.py &

# Start the main dashboard (if available)
if [ -f "launch_dashboard.py" ]; then
    echo "Starting ML Analysis Dashboard..."
    python3 launch_dashboard.py &
fi

echo "Enhanced ML Analysis Platform started successfully!"
echo "Check monitoring_reports/ for validation results and alerts."
