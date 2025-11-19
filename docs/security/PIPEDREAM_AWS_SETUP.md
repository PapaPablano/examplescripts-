# Pipedream ML Extension - AWS Configuration

The Pipedream ML extension allows you to train ML models on AWS SageMaker directly from VS Code. To use this extension, you need to configure AWS credentials.

## Quick Setup Guide

### Step 1: Get AWS Credentials
1. Log into AWS Console
2. Go to IAM (Identity and Access Management)
3. Create a new user or use existing user
4. Attach the `AmazonSageMakerFullAccess` policy
5. Generate Access Key and Secret Key

### Step 2: Configure Credentials (Choose One Method)

#### Method A: Environment Variables (.env file)
Add to your `.env` file:
```
AWS_ACCESS_KEY_ID=your_aws_access_key_here
AWS_SECRET_ACCESS_KEY=your_aws_secret_key_here
AWS_DEFAULT_REGION=us-east-1
```

#### Method B: AWS Credentials File
Create `~/.aws/credentials`:
```
[default]
aws_access_key_id = your_aws_access_key_here
aws_secret_access_key = your_aws_secret_key_here
```

Create `~/.aws/config`:
```
[default]
region = us-east-1
output = json
```

#### Method C: Streamlit Secrets (for dashboard use)
Add to `~/.streamlit/secrets.toml`:
```toml
AWS_ACCESS_KEY_ID = "your_aws_access_key_here"
AWS_SECRET_ACCESS_KEY = "your_aws_secret_key_here"
AWS_DEFAULT_REGION = "us-east-1"
```

### Step 3: Verify Configuration
Run this command to test your credentials:
```bash
python -c "
from main_production_system.core.secure_secrets import get_aws_access_key, get_aws_secret_key
print('AWS Access Key:', 'Configured' if get_aws_access_key() else 'Not found')
print('AWS Secret Key:', 'Configured' if get_aws_secret_key() else 'Not found')
"
```

### Step 4: Use the Extension
1. Open Command Palette (`Cmd+Shift+P`)
2. Type "Pipedream: Configure API Key" and run the command
3. Follow the prompts to set up your AWS credentials
4. You can now train models using the `pdtrain.yaml` configuration

## Security Notes
- ⚠️ Never commit AWS credentials to git
- ✅ AWS credentials are already excluded in `.gitignore`
- ✅ Use IAM roles with minimal required permissions
- ✅ Rotate credentials regularly

## Pipedream Configuration Files
- `pdtrain.yaml` - Main configuration for ML training
- `.env` - Environment variables (local development)
- `~/.aws/credentials` - AWS credentials file
- `~/.streamlit/secrets.toml` - Streamlit secrets (if using dashboard)

## Support
For issues with the Pipedream ML extension:
1. Check VS Code Output panel for Pipedream logs
2. Verify AWS credentials are correctly configured
3. Ensure you have sufficient AWS permissions for SageMaker