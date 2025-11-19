#!/bin/bash
# TimescaleDB Configuration Helper
# This script helps set up environment variables for TimescaleDB

echo "=========================================="
echo "TimescaleDB Configuration Helper"
echo "=========================================="
echo ""

# Prompt for database connection details
read -p "TimescaleDB Host [localhost]: " DB_HOST
DB_HOST=${DB_HOST:-localhost}

read -p "TimescaleDB Port [5432]: " DB_PORT
DB_PORT=${DB_PORT:-5432}

read -p "Database Name [timescale]: " DB_NAME
DB_NAME=${DB_NAME:-timescale}

read -p "Database User [postgres]: " DB_USER
DB_USER=${DB_USER:-postgres}

read -sp "Database Password: " DB_PASSWORD
echo ""

# Export environment variables
export TIMESCALEDB_HOST=$DB_HOST
export TIMESCALEDB_PORT=$DB_PORT
export TIMESCALEDB_DATABASE=$DB_NAME
export TIMESCALEDB_USER=$DB_USER
export TIMESCALEDB_PASSWORD=$DB_PASSWORD

echo ""
echo "✅ Environment variables set for this session:"
echo "   TIMESCALEDB_HOST=$TIMESCALEDB_HOST"
echo "   TIMESCALEDB_PORT=$TIMESCALEDB_PORT"
echo "   TIMESCALEDB_DATABASE=$TIMESCALEDB_DATABASE"
echo "   TIMESCALEDB_USER=$TIMESCALEDB_USER"
echo "   TIMESCALEDB_PASSWORD=***"
echo ""
echo "To make these permanent, add to your ~/.bashrc or ~/.zshrc:"
echo ""
echo "export TIMESCALEDB_HOST=$TIMESCALEDB_HOST"
echo "export TIMESCALEDB_PORT=$TIMESCALEDB_PORT"
echo "export TIMESCALEDB_DATABASE=$TIMESCALEDB_DATABASE"
echo "export TIMESCALEDB_USER=$TIMESCALEDB_USER"
echo "export TIMESCALEDB_PASSWORD='$DB_PASSWORD'"
echo ""
echo "Or run: source scripts/configure_timescaledb.sh"
echo ""
echo "Next steps:"
echo "  1. Run schema setup: python3 scripts/setup_timescaledb_schema.py"
echo "  2. Test connection: python3 scripts/test_market_hours.py"
echo ""
