#!/usr/bin/env python3
"""
Setup TimescaleDB Market Calendar Schema

This script executes the market_calendar table creation and population.
Run this after setting up your TimescaleDB instance.

Usage:
    python3 scripts/setup_timescaledb_schema.py
"""

import os
import sys
from pathlib import Path

try:
    import psycopg2
    from psycopg2.extras import execute_values
    PSYCOPG2_AVAILABLE = True
except ImportError:
    print("❌ psycopg2 not available. Install with: pip install psycopg2-binary")
    sys.exit(1)

# Get database connection parameters from environment
DB_HOST = os.getenv('TIMESCALEDB_HOST', 'localhost')
DB_PORT = int(os.getenv('TIMESCALEDB_PORT', '5432'))
DB_NAME = os.getenv('TIMESCALEDB_DATABASE', 'timescale')
DB_USER = os.getenv('TIMESCALEDB_USER', 'postgres')
DB_PASSWORD = os.getenv('TIMESCALEDB_PASSWORD', '')

# Get schema file path
project_root = Path(__file__).parent.parent
schema_file = project_root / 'main_production_system' / 'data_infrastructure' / 'timescale_schema.sql'


def main():
    """Execute TimescaleDB schema setup"""
    
    print("=" * 70)
    print("TimescaleDB Market Calendar Schema Setup")
    print("=" * 70)
    print(f"\nDatabase: {DB_USER}@{DB_HOST}:{DB_PORT}/{DB_NAME}")
    print(f"Schema file: {schema_file}")
    
    if not schema_file.exists():
        print(f"❌ Schema file not found: {schema_file}")
        sys.exit(1)
    
    # Read SQL schema
    with open(schema_file, 'r') as f:
        sql_schema = f.read()
    
    # Connect to database
    print("\n📡 Connecting to TimescaleDB...")
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            connect_timeout=10
        )
        print("✅ Connected successfully")
    except psycopg2.OperationalError as e:
        print(f"❌ Connection failed: {e}")
        print("\n💡 Troubleshooting:")
        print("   1. Ensure TimescaleDB is running")
        print("   2. Check environment variables:")
        print(f"      TIMESCALEDB_HOST={DB_HOST}")
        print(f"      TIMESCALEDB_PORT={DB_PORT}")
        print(f"      TIMESCALEDB_DATABASE={DB_NAME}")
        print(f"      TIMESCALEDB_USER={DB_USER}")
        print(f"      TIMESCALEDB_PASSWORD={'***' if DB_PASSWORD else '(not set)'}")
        sys.exit(1)
    
    # Execute schema
    print("\n📝 Executing schema...")
    try:
        with conn.cursor() as cur:
            # Execute the entire schema (split by semicolons)
            cur.execute(sql_schema)
            conn.commit()
        print("✅ Schema executed successfully")
        
        # Verify table was created
        with conn.cursor() as cur:
            cur.execute("""
                SELECT COUNT(*) 
                FROM market_calendar 
                WHERE is_trading_day = TRUE
            """)
            trading_days = cur.fetchone()[0]
            print(f"✅ Market calendar populated: {trading_days} trading days")
            
    except Exception as e:
        conn.rollback()
        print(f"❌ Schema execution failed: {e}")
        sys.exit(1)
    finally:
        conn.close()
        print("\n✅ Setup complete!")
        print("=" * 70)


if __name__ == "__main__":
    main()
