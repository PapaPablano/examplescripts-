#!/bin/bash
# Setup script for Python 3.11/3.12 environment with TensorFlow support
# This resolves TensorFlow compatibility issues with Python 3.13

set -e

echo "=================================="
echo "Python Environment Setup"
echo "=================================="
echo ""

# Check if pyenv is installed
if ! command -v pyenv &> /dev/null; then
    echo "❌ pyenv not found. Installing pyenv..."
    echo ""
    echo "Run these commands to install pyenv:"
    echo "  brew install pyenv"
    echo "  echo 'export PYENV_ROOT=\"\$HOME/.pyenv\"' >> ~/.zshrc"
    echo "  echo 'export PATH=\"\$PYENV_ROOT/bin:\$PATH\"' >> ~/.zshrc"
    echo "  echo 'eval \"\$(pyenv init --path)\"' >> ~/.zshrc"
    echo "  echo 'eval \"\$(pyenv init -)\"' >> ~/.zshrc"
    echo "  source ~/.zshrc"
    echo ""
    exit 1
fi

echo "✓ pyenv found"
echo ""

# Recommended Python version
PYTHON_VERSION="3.11.9"

echo "Checking for Python ${PYTHON_VERSION}..."
if ! pyenv versions | grep -q "${PYTHON_VERSION}"; then
    echo "Installing Python ${PYTHON_VERSION}..."
    pyenv install ${PYTHON_VERSION}
else
    echo "✓ Python ${PYTHON_VERSION} already installed"
fi

echo ""
echo "Setting local Python version to ${PYTHON_VERSION}..."
pyenv local ${PYTHON_VERSION}

echo ""
echo "Current Python version:"
python --version

echo ""
echo "Removing old virtual environment..."
rm -rf .venv

echo ""
echo "Creating new virtual environment with Python ${PYTHON_VERSION}..."
python -m venv .venv

echo ""
echo "Activating virtual environment..."
source .venv/bin/activate

echo ""
echo "Upgrading pip..."
pip install --upgrade pip

echo ""
echo "Installing TensorFlow 2.16.1..."
pip install "tensorflow==2.16.1"

echo ""
echo "Verifying TensorFlow installation..."
python -c "import tensorflow as tf; print('✓ TensorFlow:', tf.__version__); print('✓ GPU Available:', len(tf.config.list_physical_devices('GPU')) > 0)"

echo ""
echo "Installing core dependencies..."
pip install pandas numpy xgboost scikit-learn scipy statsmodels

echo ""
echo "Installing ML and monitoring tools..."
pip install mlflow pydantic streamlit plotly

echo ""
echo "=================================="
echo "✓ Setup Complete!"
echo "=================================="
echo ""
echo "To activate this environment in the future:"
echo "  source .venv/bin/activate"
echo ""
echo "To verify TensorFlow:"
echo "  python -c 'import tensorflow as tf; print(tf.__version__)'"
echo ""
echo "To run the dashboard:"
echo "  streamlit run kaggle_inspired_dashboard/app.py"
echo ""
