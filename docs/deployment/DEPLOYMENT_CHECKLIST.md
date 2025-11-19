# Deployment Checklist

This checklist ensures a smooth deployment of the ML-enhanced Unified Trading Dashboard to both local and cloud environments.

## Table of Contents

1. [Pre-Deployment Requirements](#pre-deployment-requirements)
2. [Local Deployment](#local-deployment)
3. [Streamlit Cloud Deployment](#streamlit-cloud-deployment)
4. [Post-Deployment Verification](#post-deployment-verification)
5. [Troubleshooting](#troubleshooting)

## Pre-Deployment Requirements

### Code Readiness

- [ ] All tests pass locally (see [TESTING_GUIDE.md](../testing/TESTING_GUIDE.md))
- [ ] No syntax errors: `python -m py_compile main_production_system/dashboard/unified_dashboard.py`
- [ ] All imports work: Run import verification tests
- [ ] Code is committed to Git repository
- [ ] GitHub repository is accessible

### Configuration Files

- [ ] `requirements.txt` is up to date with all dependencies
- [ ] `main_production_system/requirements.txt` is up to date
- [ ] `main_production_system/config/model_config.yaml` is configured
- [ ] `.streamlit/secrets.toml` is created (local only - see [SECRETS_SETUP.md](./SECRETS_SETUP.md))
- [ ] GitHub repository secrets are configured (see [GITHUB_SECRETS.md](./GITHUB_SECRETS.md))

### API Keys and Secrets

- [ ] Polygon API key obtained
- [ ] Alpha Vantage API key obtained (optional)
- [ ] Finnhub API key obtained (optional)
- [ ] API keys added to local secrets file
- [ ] API keys added to GitHub repository secrets (for CI/CD)
- [ ] API keys ready for Streamlit Cloud (for cloud deployment)

### Model Files

- [ ] Model files exist and are accessible
- [ ] Model paths are correctly configured in `model_config.yaml`
- [ ] Model files are not too large for deployment (< 100MB recommended)
- [ ] Model loading has been tested locally

## Local Deployment

### Step 1: Environment Setup

```bash
# Navigate to project directory
cd /Users/ericpeterson/Attention-Based\ Multi-Timeframe-Transformer

# Activate virtual environment
source .venv/bin/activate

# Verify Python version (should be 3.11+)
python --version
```

- [ ] Virtual environment activated
- [ ] Python version is 3.11 or higher

### Step 2: Install Dependencies

```bash
# Install all dependencies
pip install -r requirements.txt
pip install -r main_production_system/requirements.txt

# Verify critical packages
pip list | grep -E "streamlit|pandas|plotly|xgboost"
```

- [ ] All dependencies installed successfully
- [ ] Critical packages are present

### Step 3: Configure Secrets

```bash
# Create secrets file from template
cp .streamlit/secrets.toml.example .streamlit/secrets.toml

# Edit secrets.toml and add your API keys
# Use your preferred editor (nano, vim, code, etc.)
nano .streamlit/secrets.toml
```

- [ ] `.streamlit/secrets.toml` created
- [ ] API keys added to secrets file
- [ ] Secrets file is in `.gitignore` (should not be committed)

**Note:** See [SECRETS_SETUP.md](./SECRETS_SETUP.md) for detailed instructions.

### Step 4: Verify Configuration

```bash
# Test imports
python -c "from main_production_system.dashboard.core.ml_prediction_service import generate_price_predictions; print('✅ Imports OK')"

# Run syntax check
python -m py_compile main_production_system/dashboard/unified_dashboard.py

# Run smoke tests
pytest tests/test_dashboard_smoke.py -v
```

- [ ] All imports work
- [ ] No syntax errors
- [ ] Smoke tests pass

### Step 5: Launch Dashboard

```bash
# Start the dashboard
streamlit run main_production_system/dashboard/unified_dashboard.py
```

**Expected Result:**
- Dashboard opens automatically in browser at `http://localhost:8501`
- No errors in terminal output
- Dashboard loads successfully

- [ ] Dashboard launches without errors
- [ ] Browser opens automatically
- [ ] All sections are visible

### Step 6: Functional Verification

Verify the following features work:

- [ ] Data can be fetched for a symbol (e.g., AAPL)
- [ ] Chart displays correctly
- [ ] ML Predictions toggle is visible
- [ ] ML Predictions can be toggled on/off
- [ ] Prediction horizon slider works
- [ ] Confidence level selector works
- [ ] ML Model Breakdown section appears (if predictions enabled)
- [ ] No errors in browser console

### Step 7: Model Loading Verification

Check terminal output for model status:

- [ ] Models load successfully OR
- [ ] Graceful warning if models not found (dashboard still works)

## Streamlit Cloud Deployment

### Prerequisites

- [ ] GitHub repository is public or you have Streamlit Cloud access
- [ ] Repository is pushed to GitHub
- [ ] Main branch is up to date
- [ ] All pre-deployment requirements are met

### Step 1: Connect Repository to Streamlit Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io)
2. Sign in with your GitHub account
3. Click "New app"
4. Select your repository: `PapaPablano/Attention-Based-Multi-Timeframe-Transformer`
5. Set main file path: `main_production_system/dashboard/unified_dashboard.py`
6. Set Python version: `3.11` (or match your local version)

- [ ] Repository connected to Streamlit Cloud
- [ ] Main file path configured correctly
- [ ] Python version matches local environment

### Step 2: Configure Secrets in Streamlit Cloud

1. In Streamlit Cloud app settings, navigate to "Secrets"
2. Click "Edit secrets" or add new secrets
3. Copy contents from local `.streamlit/secrets.toml`
4. Paste into Streamlit Cloud secrets editor

**Secrets Format:**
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

- [ ] Secrets added to Streamlit Cloud
- [ ] All API keys are present
- [ ] Secrets format is correct (TOML)

**Note:** See [STREAMLIT_CLOUD_SECRETS.md](./STREAMLIT_CLOUD_SECRETS.md) for detailed instructions.

### Step 3: Configure App Settings

In Streamlit Cloud app settings:

- [ ] App title: "Unified ML Trading Dashboard"
- [ ] Auto-reload on push: Enabled (recommended)
- [ ] Show app in gallery: Optional (your choice)
- [ ] Advanced settings reviewed if needed

### Step 4: Deploy

1. Click "Deploy" or wait for auto-deploy (if enabled)
2. Wait for build to complete (2-5 minutes typically)
3. Monitor build logs for errors

**Build Process:**
- Streamlit Cloud installs dependencies from `requirements.txt`
- Installs dependencies from `main_production_system/requirements.txt`
- Runs the dashboard application
- Provides a public URL

- [ ] Deployment initiated
- [ ] Build completes successfully
- [ ] No build errors in logs

### Step 5: Verify Deployment

Once deployed, verify:

- [ ] Dashboard URL is accessible
- [ ] Dashboard loads without errors
- [ ] All pages/sections are visible
- [ ] Data fetching works (test with a symbol)
- [ ] ML features are functional
- [ ] API keys are working (data providers respond)

### Step 6: Update Monitoring Workflow

After deployment, update GitHub Actions monitoring workflow:

1. Get your Streamlit Cloud dashboard URL (e.g., `https://your-app-name.streamlit.app`)
2. Update `.github/workflows/monitoring.yml`:
   ```yaml
   DASHBOARD_URL="https://your-app-name.streamlit.app"
   curl -f "$DASHBOARD_URL" || echo "⚠️ Healthcheck failed"
   ```
3. Commit and push the update

- [ ] Monitoring workflow updated with dashboard URL
- [ ] Healthcheck can reach the dashboard

## Post-Deployment Verification

### Immediate Checks (Within 1 hour)

- [ ] Dashboard is accessible at public URL (if deployed to cloud)
- [ ] No errors in application logs
- [ ] Basic functionality works (data fetching, chart rendering)
- [ ] ML features work (predictions, breakdown)
- [ ] API keys are functional (test data provider connections)

### Day 1 Verification

- [ ] Monitor dashboard stability
- [ ] Check for any performance issues
- [ ] Verify scheduled tasks work (if applicable)
- [ ] Review error logs
- [ ] Test with multiple symbols and timeframes

### Week 1 Monitoring

- [ ] Monitor API usage (stay within rate limits)
- [ ] Check for any recurring errors
- [ ] Verify model predictions are reasonable
- [ ] Review user feedback (if applicable)
- [ ] Monitor resource usage (Streamlit Cloud)

### CI/CD Verification

- [ ] GitHub Actions CI workflow runs successfully
- [ ] Tests pass in CI environment
- [ ] Monitoring workflow runs (if configured)
- [ ] Deployment workflow works (if automated)

## Troubleshooting

### Local Deployment Issues

**Problem:** Dashboard won't start

**Solutions:**
1. Check Python version: `python --version` (must be 3.11+)
2. Verify dependencies: `pip install -r requirements.txt`
3. Check for syntax errors
4. Review logs: `main_production_system/logs/dashboard.log`

**Problem:** API keys not working

**Solutions:**
1. Verify secrets file exists: `.streamlit/secrets.toml`
2. Check key format (no extra spaces, correct quotes)
3. Test API keys independently
4. Verify keys are valid and not expired

### Streamlit Cloud Deployment Issues

**Problem:** Build fails

**Solutions:**
1. Check build logs in Streamlit Cloud
2. Verify all dependencies are in requirements.txt
3. Check Python version compatibility
4. Review error messages for specific package issues

**Problem:** Secrets not accessible

**Solutions:**
1. Verify secrets are added in Streamlit Cloud settings
2. Check TOML format is correct
3. Ensure no extra characters or formatting issues
4. Re-save secrets and redeploy

**Problem:** Dashboard loads but data fetching fails

**Solutions:**
1. Verify API keys in Streamlit Cloud secrets
2. Check API rate limits
3. Review network/firewall restrictions
4. Check data provider status

**Problem:** Models not loading

**Solutions:**
1. Verify model files are in repository or accessible
2. Check model paths in `model_config.yaml`
3. Review model file sizes (may need Git LFS for large files)
4. Check model loading logs

### Performance Issues

**Problem:** Dashboard is slow

**Solutions:**
1. Check Streamlit Cloud app resources
2. Optimize model file sizes
3. Review caching implementation
4. Consider upgrading Streamlit Cloud plan

## Rollback Procedures

If deployment fails or issues arise:

### Local Rollback

```bash
# Restore previous version from Git
git checkout <previous-commit-hash> main_production_system/dashboard/

# Or restore entire repository
git reset --hard <previous-commit-hash>
```

### Streamlit Cloud Rollback

1. Go to Streamlit Cloud app settings
2. Navigate to "Deployment history"
3. Select previous working deployment
4. Click "Redeploy" or "Rollback"

## Maintenance Checklist

Regular maintenance tasks:

- [ ] Update dependencies monthly
- [ ] Review and update API keys (if needed)
- [ ] Monitor error logs weekly
- [ ] Update model files (if new models available)
- [ ] Review and update documentation
- [ ] Test deployment process quarterly
- [ ] Update CI/CD workflows as needed

## Additional Resources

- **Testing Guide:** [../testing/TESTING_GUIDE.md](../testing/TESTING_GUIDE.md)
- **GitHub Secrets Setup:** [./GITHUB_SECRETS.md](./GITHUB_SECRETS.md)
- **Streamlit Cloud Secrets:** [./STREAMLIT_CLOUD_SECRETS.md](./STREAMLIT_CLOUD_SECRETS.md)
- **General Secrets Setup:** [./SECRETS_SETUP.md](./SECRETS_SETUP.md)
- **Streamlit Cloud Docs:** [https://docs.streamlit.io/streamlit-cloud](https://docs.streamlit.io/streamlit-cloud)
