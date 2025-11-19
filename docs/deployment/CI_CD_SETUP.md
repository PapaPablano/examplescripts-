# CI/CD Pipeline Setup Guide

This guide explains how to set up and use the CI/CD pipeline for the ML Analysis Platform.

## Overview

The CI/CD pipeline includes:
- **CI Workflow**: Code quality checks, testing, and validation
- **Deploy Workflow**: Automated deployment to Streamlit Cloud and Docker builds
- **Monitoring Workflow**: Scheduled healthchecks and notifications

## CI Workflow (`.github/workflows/ci.yml`)

### Purpose
Automatically runs code quality checks and tests on every push and pull request.

### Features
- ✅ Code formatting check (black)
- ✅ Linting (flake8)
- ✅ Syntax validation
- ✅ Import testing
- ✅ Dashboard module validation

### Triggering
- Automatically on push to `main`, `master`, or `develop`
- Automatically on pull requests
- Manually via GitHub Actions UI

### Running Locally

```bash
# Check formatting
black --check main_production_system/

# Fix formatting
black main_production_system/

# Run linter
flake8 main_production_system/ --max-line-length=100

# Check syntax
find main_production_system -name "*.py" -exec python -m py_compile {} \;
```

## Deploy Workflow (`.github/workflows/deploy.yml`)

### Purpose
Automates deployment to Streamlit Cloud and builds Docker images for AWS/GCP.

### Streamlit Cloud Deployment

**Automatic Deployment:**
1. Streamlit Cloud automatically deploys when you push to `main` or `master`
2. Ensure your Streamlit Cloud app is connected to this repository

**Manual Trigger:**
- Add `[deploy]` to your commit message, or
- Use workflow dispatch in GitHub Actions UI

**Configuration:**
- App file: `main_production_system/dashboard/unified_dashboard.py`
- Python version: 3.11
- Requirements: `main_production_system/requirements.txt`

### Docker Build

**Building Locally:**
```bash
docker build -t ml-dashboard:latest .
docker run -p 8501:8501 ml-dashboard:latest
```

**For AWS/GCP Deployment:**
1. Build the image: `docker build -t ml-dashboard:$SHA .`
2. Tag for your registry:
   ```bash
   docker tag ml-dashboard:$SHA <registry>/ml-dashboard:$SHA
   docker push <registry>/ml-dashboard:$SHA
   ```
3. Deploy to your cloud platform using the container image

**Manual Trigger:**
- Add `[docker]` to your commit message, or
- Use workflow dispatch in GitHub Actions UI

## Monitoring Workflow (`.github/workflows/monitoring.yml`)

### Purpose
Scheduled healthchecks and failure notifications.

### Schedule
- Runs every 6 hours automatically
- Can be triggered manually via workflow dispatch

### Configuration

**Healthcheck:**
1. Update the workflow file with your dashboard URL
2. Uncomment healthcheck steps
3. Configure response time thresholds

**Notifications:**

To enable Discord notifications:
1. Create a Discord webhook URL
2. Add `DISCORD_WEBHOOK_URL` to GitHub Secrets
3. Uncomment notification steps in workflow

To enable Slack notifications:
1. Create a Slack webhook URL
2. Add `SLACK_WEBHOOK_URL` to GitHub Secrets
3. Uncomment notification steps in workflow

## GitHub Secrets Setup

Add these secrets in Repository Settings → Secrets and variables → Actions:

- `POLYGON_API_KEY`: Your Polygon.io API key
- `ALPHA_VANTAGE_API_KEY`: Your Alpha Vantage API key
- `FINNHUB_API_KEY`: Your Finnhub API key
- `DISCORD_WEBHOOK_URL`: (Optional) Discord webhook for notifications
- `SLACK_WEBHOOK_URL`: (Optional) Slack webhook for notifications

## Streamlit Cloud Configuration

1. Connect your repository to Streamlit Cloud
2. Set the app file: `main_production_system/dashboard/unified_dashboard.py`
3. Add secrets in Streamlit Cloud app settings:
   - `POLYGON_API_KEY`
   - `ALPHA_VANTAGE_API_KEY`
   - `FINNHUB_API_KEY`
   - `MODEL_PATH` (optional)

## Troubleshooting

### CI Pipeline Fails

**Formatting Issues:**
```bash
black main_production_system/
git add -A
git commit -m "Format code with black"
```

**Import Errors:**
- Ensure all dependencies are in `requirements.txt`
- Check Python path configuration

### Deployment Issues

**Streamlit Cloud:**
- Verify app file path is correct
- Check that requirements.txt exists
- Review Streamlit Cloud logs

**Docker Build:**
- Ensure Dockerfile is in repository root
- Check that all requirements are listed
- Verify Docker build context

### Monitoring Issues

**Healthcheck Fails:**
- Verify dashboard URL is correct
- Check if dashboard is accessible
- Review dashboard logs for errors

## Best Practices

1. **Always test locally before pushing**
   ```bash
   # Run CI checks locally
   black --check main_production_system/
   flake8 main_production_system/
   pytest tests/
   ```

2. **Use meaningful commit messages**
   - Use `[deploy]` to trigger deployment
   - Use `[docker]` to trigger Docker build

3. **Monitor workflow runs**
   - Check GitHub Actions tab regularly
   - Fix failing checks before merging

4. **Keep secrets secure**
   - Never commit secrets to repository
   - Use GitHub Secrets for sensitive data

5. **Update workflows as needed**
   - Add new tests as features are added
   - Update deployment paths if structure changes

## Additional Resources

- [GitHub Actions Documentation](https://docs.github.com/en/actions)
- [Streamlit Cloud Documentation](https://docs.streamlit.io/streamlit-community-cloud)
- [Docker Documentation](https://docs.docker.com/)
