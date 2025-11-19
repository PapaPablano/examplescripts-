# Secrets Setup Overview

This guide provides an overview of secrets configuration for the ML Dashboard application. Secrets are required for API access to data providers and other external services.

## Table of Contents

1. [Overview](#overview)
2. [Local Development Setup](#local-development-setup)
3. [GitHub Secrets (CI/CD)](#github-secrets-cicd)
4. [Streamlit Cloud Secrets (Deployment)](#streamlit-cloud-secrets-deployment)
5. [Secret Format](#secret-format)
6. [Security Best Practices](#security-best-practices)

## Overview

The ML Dashboard requires API keys for data providers:
- **Polygon** (primary) - Stock market data
- **Alpha Vantage** (fallback) - Stock market data
- **Finnhub** (optional) - Financial data

These keys must be configured in three places:
1. **Local development** - `.streamlit/secrets.toml` file
2. **GitHub repository** - For CI/CD workflows (optional but recommended)
3. **Streamlit Cloud** - For deployed application

## Local Development Setup

For local development, create a `.streamlit/secrets.toml` file.

### Quick Setup

```bash
# Navigate to project root
cd /Users/ericpeterson/Attention-Based\ Multi-Timeframe-Transformer

# Copy template
cp .streamlit/secrets.toml.example .streamlit/secrets.toml

# Edit secrets.toml and add your API keys
nano .streamlit/secrets.toml  # or use your preferred editor
```

### File Location

```
.streamlit/secrets.toml
```

### File Format

```toml
[api_keys]
POLYGON_API_KEY = "your_actual_key_here"
ALPHA_VANTAGE_API_KEY = "your_actual_key_here"
FINNHUB_API_KEY = "your_actual_key_here"

[model_paths]
MODEL_PATH = "./xgboost_tuned_model.pkl"

[logging]
LOG_LEVEL = "INFO"
```

**Important:** 
- Replace placeholder values with your actual API keys
- Keep quotes around string values
- This file is gitignored and will never be committed

### Verification

Test that secrets are accessible:

```python
import streamlit as st

# In your Streamlit app or test script
polygon_key = st.secrets["api_keys"]["POLYGON_API_KEY"]
print(f"Polygon key configured: {bool(polygon_key)}")
```

## GitHub Secrets (CI/CD)

For GitHub Actions workflows, configure secrets in repository settings.

**Quick Link:**
- Repository: [PapaPablano/Attention-Based-Multi-Timeframe-Transformer](https://github.com/PapaPablano/Attention-Based-Multi-Timeframe-Transformer)
- Secrets Page: [Settings → Secrets and variables → Actions](https://github.com/PapaPablano/Attention-Based-Multi-Timeframe-Transformer/settings/secrets/actions)

**Required Secrets:**
- `POLYGON_API_KEY`
- `ALPHA_VANTAGE_API_KEY`
- `FINNHUB_API_KEY`

**Detailed Instructions:** See [GITHUB_SECRETS.md](./GITHUB_SECRETS.md)

## Streamlit Cloud Secrets (Deployment)

For deployed applications on Streamlit Cloud, configure secrets in the app dashboard.

**Steps:**
1. Go to [share.streamlit.io](https://share.streamlit.io)
2. Select your app
3. Go to **Settings** → **Secrets**
4. Paste your secrets (same format as local file)
5. Click **Save**

**Detailed Instructions:** See [STREAMLIT_CLOUD_SECRETS.md](./STREAMLIT_CLOUD_SECRETS.md)

## Secret Format

All three locations use the same TOML format:

```toml
[api_keys]
POLYGON_API_KEY = "your_key_here"
ALPHA_VANTAGE_API_KEY = "your_key_here"
FINNHUB_API_KEY = "your_key_here"

[model_paths]
MODEL_PATH = "./xgboost_tuned_model.pkl"

[logging]
LOG_LEVEL = "INFO"
```

### Section Descriptions

- **[api_keys]** - Required API keys for data providers
- **[model_paths]** - Optional model file paths
- **[logging]** - Optional logging configuration

## Security Best Practices

### ✅ Do:

- Use secrets management for all sensitive values
- Keep secrets organized in logical sections
- Rotate secrets regularly (every 90 days)
- Use different keys for different environments (dev/staging/prod) if possible
- Store a backup of keys in a secure password manager
- Test secrets after configuration

### ❌ Don't:

- Commit secrets to Git repositories
- Share secrets in screenshots or documentation
- Hardcode secrets in source code
- Use the same secrets across multiple apps unnecessarily
- Store secrets in unencrypted files

### File Protection

The `.streamlit/secrets.toml` file is automatically gitignored. Verify this:

```bash
# Check .gitignore includes secrets.toml
grep -q "secrets.toml" .gitignore && echo "✅ Protected" || echo "⚠️ Not in .gitignore"
```

## Getting API Keys

### Polygon API Key

1. Go to [polygon.io](https://polygon.io)
2. Sign up for an account
3. Navigate to API keys section
4. Generate a new API key
5. Copy the key (you may only see it once)

### Alpha Vantage API Key

1. Go to [alphavantage.co](https://www.alphavantage.co/support/#api-key)
2. Request a free API key
3. Check your email for the key
4. Copy the key

### Finnhub API Key

1. Go to [finnhub.io](https://finnhub.io)
2. Sign up for an account
3. Navigate to API keys section
4. Generate a new API key
5. Copy the key

## Troubleshooting

### Secrets Not Working Locally

**Problem:** `st.secrets` returns empty or None

**Solutions:**
1. Verify file exists: `.streamlit/secrets.toml`
2. Check file format (valid TOML syntax)
3. Ensure quotes around string values
4. Restart Streamlit app after changing secrets
5. Check file permissions (readable)

### Secrets Not Working in GitHub Actions

**Solutions:**
1. Verify secrets are added in repository settings
2. Check secret names match exactly (case-sensitive)
3. Review workflow logs for error messages
4. Ensure workflow has permission to access secrets

### Secrets Not Working in Streamlit Cloud

**Solutions:**
1. Verify secrets are saved in Streamlit Cloud dashboard
2. Check TOML format is correct
3. Ensure app has been redeployed after adding secrets
4. Review app logs for specific errors

## Quick Reference

### Local Development
- **File:** `.streamlit/secrets.toml`
- **Status:** ✅ Created (needs API keys filled in)
- **Gitignored:** ✅ Yes

### GitHub Repository
- **Location:** Settings → Secrets and variables → Actions
- **Status:** ⏳ Needs configuration
- **Guide:** [GITHUB_SECRETS.md](./GITHUB_SECRETS.md)

### Streamlit Cloud
- **Location:** App Settings → Secrets
- **Status:** ⏳ Needs configuration (after deployment)
- **Guide:** [STREAMLIT_CLOUD_SECRETS.md](./STREAMLIT_CLOUD_SECRETS.md)

## Checklist

Use this checklist to ensure all secrets are configured:

### Local Development
- [ ] `.streamlit/secrets.toml` file exists
- [ ] `POLYGON_API_KEY` added
- [ ] `ALPHA_VANTAGE_API_KEY` added
- [ ] `FINNHUB_API_KEY` added
- [ ] Secrets file is in `.gitignore`
- [ ] Local app can access secrets

### GitHub Repository (CI/CD)
- [ ] `POLYGON_API_KEY` added to GitHub Secrets
- [ ] `ALPHA_VANTAGE_API_KEY` added to GitHub Secrets
- [ ] `FINNHUB_API_KEY` added to GitHub Secrets
- [ ] CI workflows can access secrets

### Streamlit Cloud (Deployment)
- [ ] App deployed to Streamlit Cloud
- [ ] Secrets added to Streamlit Cloud dashboard
- [ ] All API keys configured
- [ ] Deployed app can access secrets

## Additional Resources

- **Local Setup:** This file (SECRETS_SETUP.md)
- **GitHub Secrets:** [GITHUB_SECRETS.md](./GITHUB_SECRETS.md)
- **Streamlit Cloud:** [STREAMLIT_CLOUD_SECRETS.md](./STREAMLIT_CLOUD_SECRETS.md)
- **Testing:** [../testing/TESTING_GUIDE.md](../testing/TESTING_GUIDE.md)
- **Deployment:** [DEPLOYMENT_CHECKLIST.md](./DEPLOYMENT_CHECKLIST.md)

## Next Steps

1. ✅ Configure local `.streamlit/secrets.toml` file
2. ⏳ Add secrets to GitHub repository (see [GITHUB_SECRETS.md](./GITHUB_SECRETS.md))
3. ⏳ Deploy to Streamlit Cloud and configure secrets (see [STREAMLIT_CLOUD_SECRETS.md](./STREAMLIT_CLOUD_SECRETS.md))
4. ✅ Test that secrets work in all environments
