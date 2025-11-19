#!/usr/bin/env python3
"""
Simple test dashboard to debug loading issues
"""
import streamlit as st
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

def main():
    st.set_page_config(
        page_title="Simple Test Dashboard", 
        layout="wide"
    )
    
    st.title("🧪 Simple Test Dashboard")
    st.write("If you can see this, the basic Streamlit setup is working!")
    
    # Test imports
    st.subheader("Testing Imports:")
    
    try:
        import pandas as pd
        st.success("✅ pandas imported successfully")
    except Exception as e:
        st.error(f"❌ pandas import failed: {e}")
    
    try:
        import numpy as np
        st.success("✅ numpy imported successfully")
    except Exception as e:
        st.error(f"❌ numpy import failed: {e}")
    
    try:
        from custom_trading_features import CustomTradingFeatures
        st.success("✅ custom_trading_features imported successfully")
    except Exception as e:
        st.error(f"❌ custom_trading_features import failed: {e}")
    
    try:
        import yfinance as yf
        st.success("✅ yfinance imported successfully")
    except Exception as e:
        st.error(f"❌ yfinance import failed: {e}")
    
    # Test basic functionality
    st.subheader("Basic Functionality Test:")
    
    if st.button("Test Button"):
        st.balloons()
        st.success("Button clicked successfully!")
    
    # Show system info
    st.subheader("System Info:")
    st.write(f"Python version: {sys.version}")
    st.write(f"Streamlit version: {st.__version__}")
    st.write(f"Project root: {project_root}")

if __name__ == "__main__":
    main()