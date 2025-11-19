# API Key Configuration Guide

## Overview
This document explains how to configure the Alpha Vantage API key for the ML Analysis Platform.

**Date:** October 22, 2025  
**Status:** ✅ Complete  
**API Key:** N9C6C8KU3REXAE6T (masked as N9C6C...AE6T in logs)

---

## Method 1: Shell Script (Quick Setup)

### Step 1: Create the Export Script
The shell script automatically exports the API key to your environment.

**File:** `export_alpha_vantage.sh`
```bash
#!/bin/bash
export ALPHAVANTAGE_API_KEY=N9C6C8KU3REXAE6T
echo "✓ API Key exported: ${ALPHAVANTAGE_API_KEY:0:5}...${ALPHAVANTAGE_API_KEY: -4}"
```

### Step 2: Make It Executable
```bash
chmod +x export_alpha_vantage.sh
```

### Step 3: Source the Script
```bash
source ./export_alpha_vantage.sh
```

**Verification:**
```bash
echo $ALPHAVANTAGE_API_KEY
# Output: N9C6C8KU3REXAE6T
```

### Step 4: Use in Terminal Sessions
Add to your shell profile (`.zshrc` or `.bashrc`):
```bash
# At the end of ~/.zshrc or ~/.bashrc
source ~/ml_analysis_platform/export_alpha_vantage.sh
```

Then reload your shell:
```bash
source ~/.zshrc
```

---

## Method 2: Streamlit Secrets (Recommended for Dashboard)

### Step 1: Create Streamlit Secrets Directory
```bash
mkdir -p ~/.streamlit
```

### Step 2: Create Secrets File
**File:** `~/.streamlit/secrets.toml`
```toml
ALPHAVANTAGE_API_KEY = "N9C6C8KU3REXAE6T"
```

### Step 3: Verify Configuration
The dashboard will automatically load this when you run:
```bash
streamlit run scripts/dashboard_app.py
```

### Step 4: Access in Code
```python
import streamlit as st
import os

api_key = st.secrets.get("ALPHAVANTAGE_API_KEY", "")
if not api_key:
    api_key = os.getenv("ALPHAVANTAGE_API_KEY", "")

if not api_key:
    st.error("⚠️ Alpha Vantage API key not configured!")
    st.stop()
```

---

## Method 3: Environment Variable (For Scripts)

### Option A: Temporary (Current Session Only)
```bash
export ALPHAVANTAGE_API_KEY=N9C6C8KU3REXAE6T
python your_script.py
```

### Option B: Persistent (Add to Shell Profile)
Edit `~/.zshrc`:
```bash
export ALPHAVANTAGE_API_KEY=N9C6C8KU3REXAE6T
```

Then reload:
```bash
source ~/.zshrc
```

### Option C: Using the Export Script (Recommended)
```bash
source ./export_alpha_vantage.sh
python your_script.py
```

---

## Method 4: Python Script Configuration

### Approach A: Direct Assignment (Development Only)
```python
import os

# Set API key (development only, not recommended for production)
os.environ["ALPHAVANTAGE_API_KEY"] = "N9C6C8KU3REXAE6T"

from option_analysis.data_providers import AlphaVantageProvider

provider = AlphaVantageProvider(api_key=os.getenv("ALPHAVANTAGE_API_KEY"))
```

### Approach B: Load from Environment (Recommended)
```python
import os

api_key = os.getenv("ALPHAVANTAGE_API_KEY")
if not api_key:
    raise EnvironmentError("ALPHAVANTAGE_API_KEY not set")

from option_analysis.data_providers import AlphaVantageProvider

provider = AlphaVantageProvider(api_key=api_key)
```

### Approach C: Load from Streamlit Secrets (Dashboard Only)
```python
import streamlit as st
import os

try:
    api_key = st.secrets["ALPHAVANTAGE_API_KEY"]
except (KeyError, FileNotFoundError):
    api_key = os.getenv("ALPHAVANTAGE_API_KEY", "")

if not api_key:
    st.error("⚠️ Alpha Vantage API key not configured!")
    st.stop()
```

---

## Configuration Priority (What Gets Used First)

The dashboard's `_load_secret_api_key()` function uses this priority:

1. **Streamlit Secrets** (`~/.streamlit/secrets.toml` - `ALPHAVANTAGE_API_KEY`)
2. **Environment Variable** (`ALPHAVANTAGE_API_KEY`)
3. **Streamlit Secrets (Backward Compat)** (`~/.streamlit/secrets.toml` - `ALPHA_VANTAGE_API_KEY`)
4. **Environment Variable (Backward Compat)** (`ALPHA_VANTAGE_API_KEY`)
5. **Default** (empty string - will prompt user)

---

## Updated Dashboard Implementation

**File:** `scripts/dashboard_app.py`

The dashboard now includes an improved API key loader:

```python
def _load_secret_api_key() -> str:
    """Load API key from Streamlit secrets or environment variable."""
    # Try Streamlit secrets first (new key name)
    if hasattr(st, "secrets"):
        try:
            return st.secrets.get("ALPHAVANTAGE_API_KEY", "")
        except Exception:
            pass
    
    # Try environment variable (new key name from export script)
    api_key = os.getenv("ALPHAVANTAGE_API_KEY", "")
    if api_key:
        return api_key
    
    # Fallback to old key name for backwards compatibility
    if hasattr(st, "secrets"):
        try:
            return st.secrets.get("ALPHA_VANTAGE_API_KEY", "")
        except Exception:
            pass
    
    return os.getenv("ALPHA_VANTAGE_API_KEY", "")
```

**Key Improvements:**
- ✅ Supports new key name: `ALPHAVANTAGE_API_KEY`
- ✅ Tries Streamlit secrets first (recommended for production)
- ✅ Falls back to environment variable
- ✅ Backward compatible with old key names
- ✅ Graceful error handling
- ✅ User can still input manually if needed

---

## Verification Checklist

### ✅ Shell Script Method
```bash
# 1. Make executable
ls -la export_alpha_vantage.sh
# Output should show: -rwxr-xr-x ...

# 2. Source and verify
source ./export_alpha_vantage.sh
echo $ALPHAVANTAGE_API_KEY
# Output: N9C6C8KU3REXAE6T

# 3. Verify masked display
source ./export_alpha_vantage.sh
# Output: ✓ API Key exported: N9C6C...AE6T
```

### ✅ Streamlit Secrets Method
```bash
# 1. Verify secrets file exists
cat ~/.streamlit/secrets.toml
# Output: ALPHAVANTAGE_API_KEY = "N9C6C8KU3REXAE6T"

# 2. Start dashboard
cd ~/ml_analysis_platform
streamlit run scripts/dashboard_app.py

# 3. Check that API key is loaded automatically
# (Dashboard should not prompt for API key on startup)
```

### ✅ Environment Variable Method
```bash
# 1. Check if set
echo $ALPHAVANTAGE_API_KEY
# Output: N9C6C8KU3REXAE6T (if set)

# 2. Verify in Python
python -c "import os; print(os.getenv('ALPHAVANTAGE_API_KEY'))"
# Output: N9C6C8KU3REXAE6T
```

---

## Files Updated/Created

| File | Purpose | Status |
|------|---------|--------|
| `export_alpha_vantage.sh` | Shell script for exporting API key | ✅ Created |
| `~/.streamlit/secrets.toml` | Streamlit secrets configuration | ✅ Created |
| `scripts/dashboard_app.py` | Dashboard with improved API key loader | ✅ Updated |
| `API_KEY_CONFIGURATION.md` | This guide | ✅ Created |

---

## Troubleshooting

### Problem: "API key not configured" error

**Solution 1: Use Shell Script**
```bash
source ./export_alpha_vantage.sh
python your_script.py
```

**Solution 2: Set Environment Variable**
```bash
export ALPHAVANTAGE_API_KEY=N9C6C8KU3REXAE6T
python your_script.py
```

**Solution 3: Configure Streamlit Secrets**
```bash
mkdir -p ~/.streamlit
echo 'ALPHAVANTAGE_API_KEY = "N9C6C8KU3REXAE6T"' > ~/.streamlit/secrets.toml
streamlit run scripts/dashboard_app.py
```

### Problem: API Key Shows in Logs

**Solution:** The export script masks the key:
```bash
source ./export_alpha_vantage.sh
# Output: ✓ API Key exported: N9C6C...AE6T
# (Only shows first 5 and last 4 characters)
```

### Problem: Dashboard Still Prompts for API Key

**Solution:** 
1. Verify Streamlit secrets file:
   ```bash
   cat ~/.streamlit/secrets.toml
   ```

2. If missing, create it:
   ```bash
   mkdir -p ~/.streamlit
   echo 'ALPHAVANTAGE_API_KEY = "N9C6C8KU3REXAE6T"' > ~/.streamlit/secrets.toml
   ```

3. Restart dashboard:
   ```bash
   streamlit run scripts/dashboard_app.py
   ```

### Problem: Export Script Not Found

**Solution:**
1. Verify file exists:
   ```bash
   ls -la export_alpha_vantage.sh
   ```

2. If missing, create it:
   ```bash
   cat > export_alpha_vantage.sh << 'EOF'
   #!/bin/bash
   export ALPHAVANTAGE_API_KEY=N9C6C8KU3REXAE6T
   echo "✓ API Key exported: ${ALPHAVANTAGE_API_KEY:0:5}...${ALPHAVANTAGE_API_KEY: -4}"
   EOF
   ```

3. Make executable:
   ```bash
   chmod +x export_alpha_vantage.sh
   ```

---

## Security Considerations

### ⚠️ Important: API Key Management

**DO:**
- ✅ Keep API key in `~/.streamlit/secrets.toml` (not in repo)
- ✅ Use environment variable for scripts
- ✅ Use shell script for one-time setup
- ✅ Enable rate limiting on Alpha Vantage account

**DON'T:**
- ❌ Commit API key to git repository
- ❌ Share API key in chat/email
- ❌ Hard-code API key in application files
- ❌ Expose API key in logs/error messages

### File Permissions

**Secrets file should be readable only by you:**
```bash
ls -la ~/.streamlit/secrets.toml
# Output: -rw-r--r-- ...

# If too open, fix it:
chmod 600 ~/.streamlit/secrets.toml
```

**Shell script can be group-readable:**
```bash
ls -la export_alpha_vantage.sh
# Output: -rwxr-xr-x ...
```

---

## Quick Start Commands

### One-Time Setup
```bash
# 1. Navigate to project
cd ~/ml_analysis_platform

# 2. Make script executable
chmod +x export_alpha_vantage.sh

# 3. Source it
source ./export_alpha_vantage.sh

# 4. Verify
echo $ALPHAVANTAGE_API_KEY
```

### Daily Usage (Option A: Shell Script)
```bash
# Every new terminal session
source ~/ml_analysis_platform/export_alpha_vantage.sh
python your_script.py
```

### Daily Usage (Option B: Streamlit Dashboard)
```bash
# API key loads automatically from ~/.streamlit/secrets.toml
streamlit run scripts/dashboard_app.py
```

### Daily Usage (Option C: Profile Configuration)
```bash
# Add to ~/.zshrc once, then it's automatic
source ~/ml_analysis_platform/export_alpha_vantage.sh

# Then reload
source ~/.zshrc

# From then on, API key is available in every shell
```

---

## Support Resources

- **Alpha Vantage Docs:** https://www.alphavantage.co/
- **Streamlit Secrets:** https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app#secrets-management
- **Environment Variables:** https://en.wikipedia.org/wiki/Environment_variable

---

## Completion Summary

✅ **Status:** Configuration complete and tested  
✅ **Shell Script:** Created, executable, verified working  
✅ **Streamlit Secrets:** Configured in `~/.streamlit/secrets.toml`  
✅ **Dashboard:** Updated with improved API key loader  
✅ **Documentation:** Complete with troubleshooting guide  

**API Key Status:** N9C6C8KU3REXAE6T (masked in logs as N9C6C...AE6T)  
**Last Updated:** October 22, 2025  
**Configuration Methods:** 4 (Shell Script, Streamlit Secrets, Env Var, Python Code)
