# GitHub Repository Secrets Setup Guide

This guide explains how to configure secrets in your GitHub repository for CI/CD workflows and automated testing.

## Overview

GitHub Secrets are encrypted environment variables that can be used in GitHub Actions workflows. They are never exposed in logs or to unauthorized users.

## Why Configure GitHub Secrets?

Your CI/CD workflows may need access to:
- API keys for data providers (Polygon, Alpha Vantage, Finnhub)
- Optional notification webhooks (Discord, Slack)
- Other sensitive configuration values

## Prerequisites

- GitHub repository: `PapaPablano/Attention-Based-Multi-Timeframe-Transformer`
- Admin or write access to the repository
- Your API keys ready (Polygon, Alpha Vantage, Finnhub)

## Step-by-Step Instructions

### Step 1: Navigate to Repository Settings

1. Go to your GitHub repository:
   ```
   https://github.com/PapaPablano/Attention-Based-Multi-Timeframe-Transformer
   ```

2. Click on the **"Settings"** tab (top navigation bar)

3. In the left sidebar, click **"Secrets and variables"**

4. Click **"Actions"** (under "Secrets and variables")

### Step 2: Add Secrets

For each API key, follow these steps:

#### Add Polygon API Key

1. Click **"New repository secret"** button
2. **Name:** Enter `POLYGON_API_KEY`
3. **Secret:** Paste your Polygon API key
4. Click **"Add secret"**

#### Add Alpha Vantage API Key

1. Click **"New repository secret"** button
2. **Name:** Enter `ALPHA_VANTAGE_API_KEY`
3. **Secret:** Paste your Alpha Vantage API key
4. Click **"Add secret"**

#### Add Finnhub API Key

1. Click **"New repository secret"** button
2. **Name:** Enter `FINNHUB_API_KEY`
3. **Secret:** Paste your Finnhub API key
4. Click **"Add secret"**

### Step 3: Optional Secrets (Skip for Now)

The following secrets are optional and can be added later if needed:

- `DISCORD_WEBHOOK_URL` - For Discord notifications (if setting up monitoring)
- `SLACK_WEBHOOK_URL` - For Slack notifications (if setting up monitoring)

**Note:** These are not needed for basic functionality and can be configured later if you decide to set up notifications.

## Verifying Secrets

After adding secrets, you should see them listed in the "Repository secrets" section:

- ✅ `POLYGON_API_KEY`
- ✅ `ALPHA_VANTAGE_API_KEY`
- ✅ `FINNHUB_API_KEY`

**Important:** You cannot view the actual secret values after adding them. GitHub only shows the secret names.

## Using Secrets in GitHub Actions

Secrets are automatically available in GitHub Actions workflows as environment variables.

### Example Usage in Workflow File

```yaml
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - name: Test with API keys
        env:
          POLYGON_API_KEY: ${{ secrets.POLYGON_API_KEY }}
          ALPHA_VANTAGE_API_KEY: ${{ secrets.ALPHA_VANTAGE_API_KEY }}
        run: |
          python test_data_providers.py
```

### Current Workflow Usage

Your existing workflows (`.github/workflows/ci.yml`, `.github/workflows/monitoring.yml`) may use these secrets if needed. Currently, the workflows are configured to work without secrets for basic functionality.

## Security Best Practices

### ✅ Do:

- Use GitHub Secrets for all sensitive values
- Use descriptive secret names (e.g., `POLYGON_API_KEY` not `KEY1`)
- Rotate secrets regularly (every 90 days recommended)
- Remove unused secrets

### ❌ Don't:

- Commit secrets to repository files
- Share secrets in pull request comments
- Use secrets in public forks (they won't have access)
- Store secrets in workflow files directly

## Updating Secrets

To update an existing secret:

1. Go to **Settings** → **Secrets and variables** → **Actions**
2. Find the secret you want to update
3. Click the **pencil icon** (✏️) next to the secret
4. Update the value
5. Click **"Update secret"**

## Deleting Secrets

To delete a secret:

1. Go to **Settings** → **Secrets and variables** → **Actions**
2. Find the secret you want to delete
3. Click the **trash icon** (🗑️) next to the secret
4. Confirm deletion

**Warning:** Deleting a secret will break any workflows that depend on it.

## Troubleshooting

### Secret Not Available in Workflow

**Problem:** Workflow can't access a secret

**Solutions:**
1. Verify secret name matches exactly (case-sensitive)
2. Check secret exists in repository settings
3. Ensure workflow has permission to access secrets
4. For forks, secrets are not available in PRs (by design)

### Secret Not Working

**Problem:** API calls fail even with secret configured

**Solutions:**
1. Verify secret value is correct (no extra spaces)
2. Check API key is still valid (not expired)
3. Review workflow logs for error messages
4. Test API key independently outside GitHub Actions

### Cannot Add Secret

**Problem:** "New repository secret" button is disabled or missing

**Solutions:**
1. Verify you have write/admin access to repository
2. Check you're in the correct repository
3. Ensure you're in Settings → Secrets and variables → Actions
4. Try refreshing the page

## Required Secrets Checklist

For basic CI/CD functionality, add these secrets:

- [ ] `POLYGON_API_KEY` - Primary data provider
- [ ] `ALPHA_VANTAGE_API_KEY` - Fallback data provider
- [ ] `FINNHUB_API_KEY` - Additional fallback provider

**Optional (skip for now):**

- [ ] `DISCORD_WEBHOOK_URL` - Discord notifications
- [ ] `SLACK_WEBHOOK_URL` - Slack notifications

## Additional Resources

- **GitHub Docs:** [Encrypted secrets](https://docs.github.com/en/actions/security-guides/encrypted-secrets)
- **GitHub Docs:** [Using secrets in workflows](https://docs.github.com/en/actions/security-guides/encrypted-secrets#using-encrypted-secrets-in-a-workflow)
- **Repository Settings:** [Your repo secrets page](https://github.com/PapaPablano/Attention-Based-Multi-Timeframe-Transformer/settings/secrets/actions)

## Next Steps

After configuring GitHub secrets:

1. ✅ Verify secrets are added correctly
2. ✅ Review `.github/workflows/ci.yml` to see how secrets are used
3. ✅ Push a commit to trigger CI workflow
4. ✅ Check workflow logs to verify secrets are accessible
5. ✅ Proceed with [Streamlit Cloud deployment](./STREAMLIT_CLOUD_SECRETS.md)
