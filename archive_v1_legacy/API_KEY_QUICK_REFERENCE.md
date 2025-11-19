# API Key Quick Reference Card

## 🚀 One-Line Setup
```bash
chmod +x export_alpha_vantage.sh && source export_alpha_vantage.sh && echo ✅ Ready
```

---

## 📋 Daily Usage

### Option A: Shell Script (Simplest)
```bash
source ~/ml_analysis_platform/export_alpha_vantage.sh
python your_script.py
```

### Option B: Dashboard (Auto-loads)
```bash
streamlit run scripts/dashboard_app.py
# API key loads automatically from ~/.streamlit/secrets.toml
```

### Option C: Environment Variable
```bash
export ALPHAVANTAGE_API_KEY=N9C6C8KU3REXAE6T
python your_script.py
```

---

## ✅ Verification

### Check Shell Script
```bash
source ./export_alpha_vantage.sh
echo $ALPHAVANTAGE_API_KEY
# Output: N9C6C8KU3REXAE6T
```

### Check Streamlit Secrets
```bash
cat ~/.streamlit/secrets.toml | grep ALPHAVANTAGE
# Output: ALPHAVANTAGE_API_KEY = "N9C6C8KU3REXAE6T"
```

### Check Dashboard Loading
```bash
streamlit run scripts/dashboard_app.py
# Dashboard should NOT prompt for API key on startup
```

---

## 🔧 Configuration Files

| File | Location | Purpose |
|------|----------|---------|
| `export_alpha_vantage.sh` | `/Users/ericpeterson/ml_analysis_platform/` | Export API key to environment |
| `secrets.toml` | `~/.streamlit/secrets.toml` | Streamlit dashboard secrets |
| `dashboard_app.py` | `scripts/dashboard_app.py` | Updated with new API key loader |

---

## 📊 Configuration Status

| Method | Status | Command |
|--------|--------|---------|
| Shell Script | ✅ Active | `source ./export_alpha_vantage.sh` |
| Streamlit Secrets | ✅ Active | Automatic in dashboard |
| Environment Variable | ✅ Available | `export ALPHAVANTAGE_API_KEY=...` |
| Dashboard Support | ✅ Updated | Uses new key name: `ALPHAVANTAGE_API_KEY` |

---

## 🎯 What Changed

### Files Created
- ✅ `export_alpha_vantage.sh` - Shell script for API key export
- ✅ `~/.streamlit/secrets.toml` - Streamlit secrets configuration
- ✅ `API_KEY_CONFIGURATION.md` - Comprehensive guide

### Files Updated
- ✅ `scripts/dashboard_app.py` - Improved API key loader function

### Key Features
- ✅ New key name: `ALPHAVANTAGE_API_KEY` (clearer naming)
- ✅ Streamlit secrets first (production recommended)
- ✅ Environment variable fallback
- ✅ Backward compatible with old key names
- ✅ Masked display in logs: `N9C6C...AE6T`

---

## 🆘 Troubleshooting

| Problem | Solution |
|---------|----------|
| API key not found | Run: `source ./export_alpha_vantage.sh` |
| Dashboard prompts for key | Create: `~/.streamlit/secrets.toml` |
| API key shows in logs | Key is automatically masked |
| Script not executable | Run: `chmod +x export_alpha_vantage.sh` |

---

## 📖 Full Documentation

See `API_KEY_CONFIGURATION.md` for:
- Detailed setup instructions
- Security considerations
- Advanced configuration options
- Troubleshooting guide
- Support resources

---

**Status:** ✅ Complete and Verified  
**Date:** October 22, 2025  
**API Key:** N9C6C8KU3REXAE6T (masked in logs)
