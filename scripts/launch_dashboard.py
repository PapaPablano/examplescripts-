#!/usr/bin/env python3
"""
Launch the ML Analysis Platform Dashboard

This script starts the comprehensive Streamlit dashboard with:
- Alpha Vantage API integration
- ARIMA-GARCH stock classifier
- XGBoost modeling with KDJ indicators
- Interactive data visualization
"""

import os
import sys
import subprocess
from pathlib import Path

def check_api_key():
    """Check if Alpha Vantage API key is configured."""
    api_key = os.getenv("ALPHAVANTAGE_API_KEY") or os.getenv("ALPHA_VANTAGE_API_KEY")
    
    if not api_key:
        print("⚠️  Alpha Vantage API Key Not Found")
        print("   Set your API key with one of these methods:")
        print("   1. export ALPHAVANTAGE_API_KEY=your_key_here")
        print("   2. Add to ~/.streamlit/secrets.toml:")
        print("      ALPHAVANTAGE_API_KEY = 'your_key_here'")
        print("   3. Get a free key at: https://www.alphavantage.co/")
        print()
        print("   Dashboard will still work with uploaded CSV and synthetic data!")
        return False
    
    print(f"✅ Alpha Vantage API Key configured: {api_key[:8]}...")
    return True

def main():
    """Launch the dashboard."""
    print("🚀 ML Analysis Platform Dashboard")
    print("=" * 50)
    
    # Check if we're in the right directory
    dashboard_path = Path(__file__).parent / "scripts" / "dashboard_app.py"
    if not dashboard_path.exists():
        print(f"❌ Dashboard not found at {dashboard_path}")
        print("   Please run this script from the project root directory")
        return 1
    
    # Check API key (optional)
    check_api_key()
    
    # Check if streamlit is available
    try:
        import streamlit
        print(f"✅ Streamlit {streamlit.__version__} found")
    except ImportError:
        print("❌ Streamlit not installed")
        print("   Install with: pip install streamlit")
        return 1
    
    # Launch dashboard
    print()
    print("🌐 Starting dashboard...")
    print("   Navigate to the URL shown below in your browser")
    print("   Press Ctrl+C to stop the dashboard")
    print()
    
    cmd = [sys.executable, "-m", "streamlit", "run", str(dashboard_path)]
    
    try:
        subprocess.run(cmd, check=True)
    except KeyboardInterrupt:
        print("\n👋 Dashboard stopped")
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to start dashboard: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())