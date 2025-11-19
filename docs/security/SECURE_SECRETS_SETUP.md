# Secure Secrets Management - Setup Guide

## Overview

This platform uses **Streamlit secrets** (`st.secrets`) as the primary method for storing sensitive API keys, with fallback to environment variables. This ensures:

- ✅ API keys are never hardcoded in source code
- ✅ Keys are not committed to version control
- ✅ Production-ready security practices
- ✅ Works in both Streamlit and non-Streamlit contexts

## Quick Setup

### 1. Create Streamlit Secrets Directory

```bash
mkdir -p ~/.streamlit
```

### 2. Create Secrets File

Create `~/.streamlit/secrets.toml`:

```toml
# API Keys for ML Analysis Platform
POLYGON_API_KEY = "your_polygon_api_key_here"
ALPHA_VANTAGE_API_KEY = "your_alpha_vantage_key_here"
FINNHUB_API_KEY = "your_finnhub_key_here"  # Optional
```

**⚠️ IMPORTANT**: Never commit this file to git! It's already in `.gitignore`.

### 3. Verify Setup

Run the dashboard:

```bash
streamlit run main_production_system/dashboard/main_dashboard.py
```

The dashboard will automatically load keys from `st.secrets`.

## How It Works

### Priority Order

The system uses this priority for loading API keys:

1. **Streamlit Secrets** (`st.secrets`) - Used when running Streamlit apps
2. **Environment Variables** - Used as fallback for scripts and non-Streamlit contexts

### Code Implementation

The secure secrets loader (`main_production_system/core/secure_secrets.py`) automatically:

- Checks `st.secrets` first (if in Streamlit context)
- Falls back to environment variables
- Logs warnings if keys are missing
- Never hardcodes default values

## Usage in Code

### Recommended: Use Secure Secrets Module

```python
from main_production_system.core.secure_secrets import (
    get_polygon_key,
    get_alpha_vantage_key,
    get_finnhub_key
)

# Get keys securely
polygon_key = get_polygon_key()
alpha_key = get_alpha_vantage_key()
finnhub_key = get_finnhub_key()
```

### Alternative: Use DataProviderConfig

```python
from src.option_analysis.config import DataProviderConfig

# Recommended: Use class methods
polygon_key = DataProviderConfig.get_polygon_key()
alpha_key = DataProviderConfig.get_alpha_vantage_key()

# Backward compatible: Direct access (uses secure loader internally)
polygon_key = DataProviderConfig.POLYGON_KEY
```

### Check Key Availability

```python
from main_production_system.core.secure_secrets import (
    has_api_key,
    validate_api_keys
)

# Check if a specific key is available
if has_api_key('POLYGON_API_KEY'):
    print("Polygon key configured")

# Validate all keys
status = validate_api_keys()
# Returns: {
#     'polygon': True/False,
#     'alpha_vantage': True/False,
#     'finnhub': True/False,
#     'yahoo_finance': True  # Always True (no key needed)
# }
```

## Environment Variables (Fallback)

For non-Streamlit contexts (scripts, CLI tools, etc.), use environment variables:

```bash
export POLYGON_API_KEY="your_key_here"
export ALPHA_VANTAGE_API_KEY="your_key_here"
export FINNHUB_API_KEY="your_key_here"
```

### Persistent Setup (Add to Shell Profile)

Add to `~/.zshrc` or `~/.bashrc`:

```bash
# ML Analysis Platform API Keys
export POLYGON_API_KEY="your_key_here"
export ALPHA_VANTAGE_API_KEY="your_key_here"
export FINNHUB_API_KEY="your_key_here"
```

Then reload:

```bash
source ~/.zshrc  # or source ~/.bashrc
```

## Security Best Practices

### ✅ DO:

- Store keys in `~/.streamlit/secrets.toml` for Streamlit apps
- Use environment variables for scripts
- Use `.env` files (loaded via `python-dotenv`) for development
- Rotate keys regularly
- Use different keys for development/production

### ❌ DON'T:

- Hardcode API keys in source code
- Commit secrets files to git
- Share keys in chat/slack/email
- Use production keys in development
- Log full API keys (only mask in logs)

## File Locations

### Streamlit Secrets
- **Location**: `~/.streamlit/secrets.toml`
- **Format**: TOML
- **Git**: Already in `.gitignore`

### Environment Variables
- **Location**: System environment or `.env` file
- **Git**: `.env` should be in `.gitignore`

## Troubleshooting

### Keys Not Loading in Streamlit

**Problem**: Dashboard says "API key not configured"

**Solutions**:
1. Verify `~/.streamlit/secrets.toml` exists
2. Check key names match exactly (case-sensitive)
3. Restart Streamlit server after creating/editing secrets file

```bash
# Verify secrets file
cat ~/.streamlit/secrets.toml

# Restart Streamlit
streamlit run dashboard/main_dashboard.py
```

### Keys Not Loading in Scripts

**Problem**: Scripts can't find API keys

**Solutions**:
1. Verify environment variables are set
2. Check if `.env` file is being loaded
3. Use explicit path for `.env` file

```bash
# Check environment variable
echo $POLYGON_API_KEY

# Test in Python
python3 -c "import os; print(os.getenv('POLYGON_API_KEY'))"
```

### Import Errors

**Problem**: `ImportError: cannot import name 'get_polygon_key'`

**Solutions**:
1. Verify `main_production_system/core/secure_secrets.py` exists
2. Check Python path includes project root
3. Use fallback to environment variables

```python
# Fallback approach
try:
    from main_production_system.core.secure_secrets import get_polygon_key
    key = get_polygon_key()
except ImportError:
    import os
    key = os.getenv('POLYGON_API_KEY')
```

## Migration from Hardcoded Keys

If you have code with hardcoded API keys:

### Before (❌ Insecure):
```python
polygon_key = os.getenv('POLYGON_API_KEY', 'hardcoded_key_here')
```

### After (✅ Secure):
```python
from main_production_system.core.secure_secrets import get_polygon_key

polygon_key = get_polygon_key()
if not polygon_key:
    logger.warning("POLYGON_API_KEY not configured")
```

## Example: Complete Setup

```bash
# 1. Create secrets directory
mkdir -p ~/.streamlit

# 2. Create secrets file
cat > ~/.streamlit/secrets.toml << EOF
POLYGON_API_KEY = "your_polygon_key"
ALPHA_VANTAGE_API_KEY = "your_alpha_key"
FINNHUB_API_KEY = "your_finnhub_key"
EOF

# 3. Set permissions (optional but recommended)
chmod 600 ~/.streamlit/secrets.toml

# 4. Verify
streamlit run main_production_system/dashboard/main_dashboard.py
```

## Files Updated

1. **Created**: `main_production_system/core/secure_secrets.py`
   - Secure secrets loader with `st.secrets` support

2. **Updated**: `src/option_analysis/config.py`
   - Removed hardcoded API key defaults
   - Added secure key loading methods

3. **Updated**: `main_production_system/dashboard/core/data_pipeline.py`
   - Uses secure secrets loader instead of hardcoded defaults

4. **Updated**: `main_production_system/dashboard/sidebar_controls.py`
   - Uses secure secrets loader for Polygon key

## Verification Checklist

- [ ] `~/.streamlit/secrets.toml` created
- [ ] API keys added to secrets file
- [ ] Dashboard loads without key prompts
- [ ] Environment variables set (for scripts)
- [ ] No hardcoded keys in source code
- [ ] `.gitignore` excludes secrets files

## Support

For issues or questions:
1. Check logs for warnings about missing keys
2. Verify secrets file location and format
3. Test environment variables separately
4. Check import paths in error messages

## Additional Resources

- [Streamlit Secrets Documentation](https://docs.streamlit.io/streamlit-community-cloud/deploy-your-app/secrets-management)
- [Environment Variables Best Practices](https://12factor.net/config)
- [Python-dotenv Documentation](https://pypi.org/project/python-dotenv/)

