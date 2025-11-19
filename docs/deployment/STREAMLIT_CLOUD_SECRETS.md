# Streamlit Cloud Secrets Setup Guide

This guide explains how to configure secrets in Streamlit Cloud for deploying your ML Dashboard application.

## Overview

Streamlit Cloud uses a secrets management system that mirrors your local `.streamlit/secrets.toml` file. Secrets are encrypted and accessible only to your Streamlit Cloud application.

## Why Configure Streamlit Cloud Secrets?

Your deployed dashboard needs access to:
- API keys for data providers (Polygon, Alpha Vantage, Finnhub)
- Model file paths (if needed)
- Logging configuration

## Prerequisites

- Streamlit Cloud account ([sign up here](https://share.streamlit.io))
- GitHub repository connected to Streamlit Cloud
- Your API keys ready (Polygon, Alpha Vantage, Finnhub)
- Streamlit Cloud app created (or ready to create)

## Step-by-Step Instructions

### Step 1: Access Streamlit Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io)
2. Sign in with your GitHub account
3. Navigate to your app dashboard

### Step 2: Open App Settings

1. Find your app: **"Attention-Based-Multi-Timeframe-Transformer"** (or your app name)
2. Click on the app to open it
3. Click the **"⋮"** (three dots) menu in the top right
4. Select **"Settings"**

Alternatively:
- Go directly to your app settings URL (if you know it)
- Or click "Manage app" → "Settings"

### Step 3: Navigate to Secrets

1. In the Settings page, look for **"Secrets"** in the left sidebar
2. Click on **"Secrets"**

You should see a text editor area with a message like:
```
# In secrets, each secret should look like:
# [api_keys]
# api_key = "xxx"
```

### Step 4: Add Your Secrets

Copy the contents from your local `.streamlit/secrets.toml` file and paste them into the secrets editor.

**Secrets Format:**

```toml
[api_keys]
POLYGON_API_KEY = "your_actual_polygon_key_here"
ALPHA_VANTAGE_API_KEY = "your_actual_alpha_vantage_key_here"
FINNHUB_API_KEY = "your_actual_finnhub_key_here"

[model_paths]
MODEL_PATH = "./xgboost_tuned_model.pkl"

[logging]
LOG_LEVEL = "INFO"
```

**Important Notes:**
- Replace `"your_actual_*_key_here"` with your real API keys
- Keep the quotes around string values
- Maintain proper TOML formatting (sections in brackets)
- No trailing commas in TOML

### Step 5: Save Secrets

1. Click the **"Save"** button (usually at the bottom right)
2. Wait for confirmation message
3. Your app will automatically redeploy with the new secrets

**Note:** After saving secrets, Streamlit Cloud may automatically trigger a redeployment.

## Verifying Secrets

### Check Secrets Are Saved

1. Refresh the secrets page
2. You should see your secrets (values may be partially hidden for security)
3. Secrets are now available to your Streamlit app

### Test in Your App

1. Go to your deployed app URL
2. Try to fetch data for a symbol (e.g., AAPL)
3. If data loads successfully, secrets are working correctly

### Check App Logs

1. In Streamlit Cloud, go to **"Manage app"** → **"Logs"**
2. Look for any API key related errors
3. Successful data fetches indicate secrets are configured correctly

## Accessing Secrets in Your App

Secrets are automatically loaded and available in your Streamlit app via `st.secrets`.

### Example Usage in Code

```python
import streamlit as st

# Access API keys
polygon_key = st.secrets["api_keys"]["POLYGON_API_KEY"]
alpha_vantage_key = st.secrets["api_keys"]["ALPHA_VANTAGE_API_KEY"]
finnhub_key = st.secrets["api_keys"]["FINNHUB_API_KEY"]

# Access other settings
log_level = st.secrets["logging"]["LOG_LEVEL"]
model_path = st.secrets["model_paths"]["MODEL_PATH"]
```

### Handling Missing Secrets

Your app should gracefully handle missing secrets:

```python
try:
    polygon_key = st.secrets["api_keys"]["POLYGON_API_KEY"]
except KeyError:
    st.error("⚠️ Polygon API key not configured in Streamlit Cloud secrets")
    polygon_key = None
```

## Security Best Practices

### ✅ Do:

- Use Streamlit Cloud secrets for all sensitive values
- Keep secrets organized in logical sections (`[api_keys]`, `[logging]`, etc.)
- Use descriptive secret names
- Rotate secrets regularly (every 90 days recommended)
- Test your app after updating secrets

### ❌ Don't:

- Commit secrets to your GitHub repository
- Share secrets in screenshots or documentation
- Use the same API keys across multiple apps without need
- Store secrets in code comments or configuration files

## Updating Secrets

To update existing secrets:

1. Go to **"Settings"** → **"Secrets"**
2. Modify the secret values in the editor
3. Click **"Save"**
4. App will automatically redeploy

**Note:** After updating secrets, it may take 1-2 minutes for changes to take effect.

## Removing Secrets

To remove a secret:

1. Go to **"Settings"** → **"Secrets"**
2. Delete the secret line from the editor
3. Click **"Save"**

**Warning:** Removing a secret will break functionality that depends on it. Ensure your app handles missing secrets gracefully.

## Troubleshooting

### Secrets Not Working

**Problem:** API calls fail even though secrets are configured

**Solutions:**
1. Verify secret names match exactly (case-sensitive)
2. Check TOML format is correct (proper brackets, quotes)
3. Ensure no extra spaces or characters
4. Verify API keys are still valid (not expired)
5. Check app logs for specific error messages

### Secrets Not Saving

**Problem:** "Save" button doesn't work or secrets don't persist

**Solutions:**
1. Check TOML syntax is valid
2. Verify no special characters breaking the format
3. Try refreshing the page and re-entering
4. Check browser console for JavaScript errors
5. Try a different browser

### App Won't Deploy After Adding Secrets

**Problem:** Deployment fails after configuring secrets

**Solutions:**
1. Check TOML syntax in secrets editor
2. Verify all brackets and quotes are properly closed
3. Review deployment logs for specific errors
4. Try removing secrets temporarily to isolate the issue
5. Ensure secret names don't conflict with reserved names

### Cannot Access Secrets Page

**Problem:** "Secrets" option is missing or inaccessible

**Solutions:**
1. Verify you're the app owner or have admin access
2. Check you're signed into the correct Streamlit Cloud account
3. Ensure the app exists and is not deleted
4. Try accessing via direct URL: `https://share.streamlit.io/<username>/<app-name>/settings`

### Secret Values Partially Visible

**Problem:** Can't see full secret values after saving

**Solutions:**
- This is **normal and expected** behavior for security
- Streamlit Cloud partially hides secret values in the UI
- You cannot retrieve full values once saved (by design)
- Keep a backup of your secrets in a secure password manager

## Local vs Cloud Secrets

### Local Development

- Secrets stored in `.streamlit/secrets.toml` (gitignored)
- Accessed via `st.secrets` (same as cloud)
- File is local only, never committed to Git

### Streamlit Cloud

- Secrets stored in Streamlit Cloud dashboard
- Accessed via `st.secrets` (same API)
- Encrypted and secure in cloud

### Keeping in Sync

It's recommended to keep local and cloud secrets in sync:

1. Update local `.streamlit/secrets.toml` first
2. Test locally to verify changes work
3. Copy updated secrets to Streamlit Cloud
4. Verify cloud deployment works

## Required Secrets Checklist

For full functionality, configure these secrets:

- [ ] `[api_keys]` section
  - [ ] `POLYGON_API_KEY`
  - [ ] `ALPHA_VANTAGE_API_KEY`
  - [ ] `FINNHUB_API_KEY`
- [ ] `[model_paths]` section (optional)
  - [ ] `MODEL_PATH`
- [ ] `[logging]` section (optional)
  - [ ] `LOG_LEVEL`

## Secret Structure Reference

```toml
# API Keys Section
[api_keys]
POLYGON_API_KEY = "your_key_here"
ALPHA_VANTAGE_API_KEY = "your_key_here"
FINNHUB_API_KEY = "your_key_here"

# Model Paths Section (optional)
[model_paths]
MODEL_PATH = "./xgboost_tuned_model.pkl"

# Logging Configuration (optional)
[logging]
LOG_LEVEL = "INFO"

# Add more sections as needed
# [custom_section]
# custom_key = "custom_value"
```

## Additional Resources

- **Streamlit Cloud Docs:** [Secrets management](https://docs.streamlit.io/streamlit-cloud/get-started/deploy-an-app/connect-to-data-sources/secrets-management)
- **TOML Format:** [TOML specification](https://toml.io/en/)
- **Streamlit Secrets API:** [st.secrets documentation](https://docs.streamlit.io/library/api-reference/connections/st.secrets)

## Next Steps

After configuring Streamlit Cloud secrets:

1. ✅ Verify secrets are saved correctly
2. ✅ Test your deployed app with data fetching
3. ✅ Check app logs for any secret-related errors
4. ✅ Update monitoring workflow with your app URL (see [DEPLOYMENT_CHECKLIST.md](./DEPLOYMENT_CHECKLIST.md))
5. ✅ Monitor API usage to stay within rate limits
