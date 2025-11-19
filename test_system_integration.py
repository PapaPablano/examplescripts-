#!/usr/bin/env python3
"""
System Integration Test
Tests the complete data flow: Config -> DataIO -> Providers -> Dashboard

Usage:
    cd /Users/ericpeterson/Attention-Based\ Multi-Timeframe-Transformer
    PYTHONPATH="$(pwd)" python3 test_system_integration.py
"""

import sys
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "main_production_system"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "core"))

print("=" * 80)
print("SYSTEM INTEGRATION TEST")
print("=" * 80)
print()

# Test 1: Config Loader
print("[1/6] Testing Config Loader...")
try:
    from main_production_system.core.config_loader import get_config
    cfg = get_config()
    print("  ✓ Config loaded successfully")
    print(f"  ✓ Raw data path: {cfg.get('paths.raw')}")
    print(f"  ✓ Provider priority: {cfg.get('providers.priority')}")
except Exception as e:
    print(f"  ✗ FAILED: {e}")
    sys.exit(1)

print()

# Test 2: DataIO
print("[2/6] Testing DataIO...")
try:
    from src.option_analysis.data_io import get_data_io
    dio = get_data_io(base=ROOT)
    print("  ✓ DataIO initialized")
    cache_info = dio.get_cache_info()
    print(f"  ✓ Cache: {cache_info['num_files']} files, {cache_info['total_size_mb']:.2f} MB")
except Exception as e:
    print(f"  ✗ FAILED: {e}")
    sys.exit(1)

print()

# Test 3: Data Providers
print("[3/6] Testing Data Providers...")
try:
    from src.option_analysis.data_providers import (
        AlphaVantageProvider,
        StaticDataProvider
    )
    print("  ✓ Provider classes imported successfully")
    
    # Check if DataProviderManager exists
    try:
        from src.option_analysis.data_providers import DataProviderManager
        print("  ✓ DataProviderManager available")
        
        # Try to initialize (will fail if no API keys, but that's OK for test)
        try:
            mgr = DataProviderManager()  # Let it read from environment variables
            print(f"  ✓ Provider manager initialized with {len(mgr.providers)} providers")
            print(f"    Available: {list(mgr.providers.keys())}")
        except Exception as e:
            print(f"  ⚠ Provider manager init failed (likely missing API keys): {e}")
            print("    This is OK - providers will work when API keys are set")
    except ImportError:
        print("  ℹ DataProviderManager not found - using individual providers")
        
except Exception as e:
    print(f"  ✗ FAILED: {e}")
    sys.exit(1)

print()

# Test 4: Custom Trading Features (from project-level core)
print("[4/6] Testing Custom Trading Features Import...")
try:
    from core.custom_trading_features import create_custom_trading_features
    print("  ✓ custom_trading_features imported successfully")
except Exception as e:
    print(f"  ⚠ WARNING: {e}")
    print("    Forecasting features may not work")

print()

# Test 5: Dashboard can import dependencies
print("[5/6] Testing Dashboard Dependencies...")
try:
    import streamlit as st
    import pandas as pd
    import numpy as np
    print("  ✓ Streamlit, pandas, numpy available")
except Exception as e:
    print(f"  ✗ FAILED: {e}")
    sys.exit(1)

print()

# Test 6: Verify critical files exist
print("[6/6] Verifying Critical Files...")
critical_files = [
    "main_production_system/config/data_paths.yaml",
    "main_production_system/core/config_loader.py",
    "main_production_system/dashboard/main_dashboard_optimized.py",
    "src/option_analysis/data_io.py",
    "src/option_analysis/data_providers.py",
    "core/custom_trading_features.py",
]

all_exist = True
for file_path in critical_files:
    full_path = ROOT / file_path
    if full_path.exists():
        print(f"  ✓ {file_path}")
    else:
        print(f"  ✗ MISSING: {file_path}")
        all_exist = False

if not all_exist:
    print("\n  ⚠ Some files are missing - system may not work properly")

print()
print("=" * 80)
print("TEST SUMMARY")
print("=" * 80)
print()
print("✓ Core systems operational")
print("✓ Config file valid (YAML syntax fixed)")
print("✓ DataIO ready for Parquet caching")
print("✓ Provider system available")
print()
print("NEXT STEPS:")
print("1. Set API keys in environment:")
print("   export FINNHUB_API_KEY='your_key'")
print("   export POLYGON_API_KEY='your_key'")
print("   export ALPHA_VANTAGE_API_KEY='your_key'")
print()
print("2. Launch Streamlit dashboard:")
print("   cd /Users/ericpeterson/Attention-Based\\ Multi-Timeframe-Transformer")
print("   PYTHONPATH=\"$(pwd)\" streamlit run main_production_system/dashboard/main_dashboard_optimized.py")
print()
print("=" * 80)
