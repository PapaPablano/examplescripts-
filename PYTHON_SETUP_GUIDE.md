# Python 3.11/3.12 Setup Guide for TensorFlow Support

## Problem
Python 3.13 is too new - TensorFlow doesn't have compatible binaries yet:
- ❌ TensorFlow 2.20.0 has critical bugs on macOS ARM64
- ❌ TensorFlow 2.16-2.19 have no Python 3.13 support

## Solution
Downgrade to Python 3.11.9 (stable, well-tested, full TensorFlow support)

---

## Quick Setup (Automated)

```bash
# Run the setup script
./setup_python311.sh
```

This script will:
1. Install Python 3.11.9 via pyenv
2. Create a new virtual environment
3. Install TensorFlow 2.16.1
4. Install all core dependencies
5. Verify the installation

---

## Manual Setup (Step by Step)

### 1. Install pyenv (if not already installed)

```bash
# Install pyenv
brew install pyenv

# Add to shell configuration
echo 'export PYENV_ROOT="$HOME/.pyenv"' >> ~/.zshrc
echo 'export PATH="$PYENV_ROOT/bin:$PATH"' >> ~/.zshrc
echo 'eval "$(pyenv init --path)"' >> ~/.zshrc
echo 'eval "$(pyenv init -)"' >> ~/.zshrc

# Reload shell
source ~/.zshrc
```

### 2. Install Python 3.11.9

```bash
# List available versions
pyenv install --list | grep 3.11

# Install Python 3.11.9 (recommended)
pyenv install 3.11.9

# Or Python 3.12.7 (also compatible)
# pyenv install 3.12.7
```

### 3. Set Local Python Version

```bash
cd /Users/ericpeterson/Attention-Based\ Multi-Timeframe-Transformer

# Set Python 3.11.9 for this project
pyenv local 3.11.9

# Verify
python --version
# Should show: Python 3.11.9
```

### 4. Create New Virtual Environment

```bash
# Remove old venv
rm -rf .venv

# Create new venv with Python 3.11.9
python -m venv .venv

# Activate
source .venv/bin/activate

# Upgrade pip
pip install --upgrade pip
```

### 5. Install TensorFlow

```bash
# Install TensorFlow 2.16.1 (stable for Python 3.11)
pip install "tensorflow==2.16.1"

# Verify installation
python -c "import tensorflow as tf; print('TensorFlow:', tf.__version__)"

# Check GPU support (Apple Silicon)
python -c "import tensorflow as tf; print('GPU devices:', tf.config.list_physical_devices('GPU'))"
```

### 6. Install Project Dependencies

```bash
# Install core dependencies
pip install pandas numpy xgboost scikit-learn scipy statsmodels

# Install monitoring tools
pip install mlflow pydantic

# Install dashboard dependencies
pip install streamlit plotly

# Install all from requirements.txt (excluding TensorFlow)
pip install -r requirements.txt
```

---

## Verification

### Test TensorFlow

```python
# test_tensorflow.py
import tensorflow as tf
import numpy as np

print("=" * 60)
print("TensorFlow Installation Test")
print("=" * 60)
print(f"TensorFlow version: {tf.__version__}")
print(f"GPU available: {len(tf.config.list_physical_devices('GPU')) > 0}")
print(f"CPU devices: {tf.config.list_physical_devices('CPU')}")
print(f"GPU devices: {tf.config.list_physical_devices('GPU')}")

# Simple computation test
a = tf.constant([[1.0, 2.0], [3.0, 4.0]])
b = tf.constant([[1.0, 1.0], [0.0, 1.0]])
c = tf.matmul(a, b)

print("\nSimple matrix multiplication:")
print(c.numpy())
print("\n✓ TensorFlow is working correctly!")
```

Run: `python test_tensorflow.py`

### Test Project

```bash
# Test data validation
python tests/data_expectations.py

# Test model training
python -m kaggle_inspired_dashboard.models.train_ensemble --symbol AAPL

# Run dashboard
streamlit run kaggle_inspired_dashboard/app.py
```

---

## Why Python 3.11.9?

1. **Stable**: Long-term support, battle-tested
2. **Compatible**: Full TensorFlow 2.16.1 support
3. **Performance**: Optimized for Apple Silicon
4. **Ecosystem**: All major libraries support 3.11
5. **Recommended**: Official TensorFlow documentation suggests 3.9-3.11

---

## Alternative: Python 3.12

Python 3.12 also works with TensorFlow 2.16.1:

```bash
pyenv install 3.12.7
pyenv local 3.12.7
# ... follow same steps
```

---

## Troubleshooting

### pyenv not found
```bash
# Install via Homebrew
brew install pyenv

# Or manual install
curl https://pyenv.run | bash
```

### Python build fails
```bash
# Install build dependencies
brew install openssl readline sqlite3 xz zlib

# Set flags for Apple Silicon
export CFLAGS="-I$(brew --prefix openssl)/include"
export LDFLAGS="-L$(brew --prefix openssl)/lib"

# Retry installation
pyenv install 3.11.9
```

### TensorFlow import fails
```bash
# Reinstall with no cache
pip install --no-cache-dir "tensorflow==2.16.1"

# Or try tensorflow-macos for Apple Silicon
pip install tensorflow-macos==2.16.1 tensorflow-metal==1.1.0
```

### Virtual environment issues
```bash
# Complete cleanup
rm -rf .venv
rm -rf __pycache__
find . -name "*.pyc" -delete

# Start fresh
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
```

---

## Quick Reference

| Task | Command |
|------|---------|
| List Python versions | `pyenv versions` |
| Show current version | `python --version` |
| Switch version | `pyenv local 3.11.9` |
| Activate venv | `source .venv/bin/activate` |
| Check TensorFlow | `python -c "import tensorflow as tf; print(tf.__version__)"` |
| Run dashboard | `streamlit run kaggle_inspired_dashboard/app.py` |

---

## Summary

✓ Python 3.11.9 is the recommended version for this project
✓ Full TensorFlow 2.16.1 support on macOS ARM64
✓ All dependencies compatible
✓ Stable and well-tested ecosystem

Run `./setup_python311.sh` to automate the entire process!
