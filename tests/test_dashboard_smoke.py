"""
Smoke tests for the Unified ML Trading Dashboard.

These tests verify basic functionality and can be run in CI/CD pipelines.
"""

import pytest
import requests
import time
import subprocess
import sys
from pathlib import Path


@pytest.fixture(scope="session")
def dashboard_url():
    """Get the dashboard URL (assumes running on localhost:8501)."""
    return "http://localhost:8501"


@pytest.fixture(scope="session")
def start_streamlit_server():
    """
    Start Streamlit server in background for testing.
    
    Note: This assumes Streamlit is already running.
    For CI/CD, you may want to start it differently.
    """
    # In CI/CD, you might start the server here
    # For now, we assume it's already running
    yield
    # Cleanup if needed


def test_dashboard_http_response(dashboard_url):
    """Test that dashboard serves HTTP 200 response."""
    try:
        response = requests.get(dashboard_url, timeout=10)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        assert "text/html" in response.headers.get("content-type", ""), "Expected HTML content"
    except requests.exceptions.ConnectionError:
        pytest.skip("Dashboard not running. Start with: streamlit run main_production_system/dashboard/unified_dashboard.py")
    except requests.exceptions.Timeout:
        pytest.fail("Dashboard response timeout - server may be hung")


def test_dashboard_loads_without_error(dashboard_url):
    """Test that dashboard loads without critical errors."""
    try:
        response = requests.get(dashboard_url, timeout=10)
        assert response.status_code == 200
        
        # Check for common error indicators in HTML
        html_content = response.text.lower()
        assert "streamlit" in html_content, "Streamlit not detected in response"
        
        # Should not contain critical error messages
        critical_errors = [
            "traceback",
            "internal server error",
            "500 error"
        ]
        for error in critical_errors:
            assert error not in html_content, f"Critical error detected: {error}"
            
    except requests.exceptions.ConnectionError:
        pytest.skip("Dashboard not running")


def test_dashboard_responds_in_reasonable_time(dashboard_url):
    """Test that dashboard responds within reasonable time (<5 seconds)."""
    try:
        start_time = time.time()
        response = requests.get(dashboard_url, timeout=10)
        elapsed = time.time() - start_time
        
        assert response.status_code == 200
        assert elapsed < 5.0, f"Dashboard took {elapsed:.2f}s to respond (expected <5s)"
        
    except requests.exceptions.ConnectionError:
        pytest.skip("Dashboard not running")


def test_imports_work():
    """Test that key dashboard modules can be imported."""
    try:
        # Test core imports
        from main_production_system.dashboard.core.cache_manager import (
            initialize_session_state,
            initialize_models_in_session
        )
        from main_production_system.dashboard.core.model_manager import (
            load_ml_models,
            get_model_status
        )
        from main_production_system.dashboard.core.healthcheck import (
            check_dashboard_health
        )
        assert True
    except ImportError as e:
        pytest.fail(f"Import error: {e}")


def test_model_config_file_exists():
    """Test that model configuration file exists and is valid YAML."""
    config_path = Path("main_production_system/config/model_config.yaml")
    
    if config_path.exists():
        try:
            import yaml
            with open(config_path, 'r') as f:
                config = yaml.safe_load(f)
                assert isinstance(config, dict), "Config should be a dictionary"
                assert 'models' in config, "Config should have 'models' section"
        except Exception as e:
            pytest.fail(f"Config file is not valid YAML: {e}")
    else:
        pytest.skip("Config file not found (optional)")


def test_logging_config_exists():
    """Test that logging configuration module exists and can be imported."""
    try:
        from main_production_system.dashboard.core.logging_config import (
            setup_dashboard_logging,
            get_logger
        )
        assert True
    except ImportError as e:
        pytest.fail(f"Logging config import error: {e}")


def test_syntax_check():
    """Test that main dashboard file has no syntax errors."""
    dashboard_file = Path("main_production_system/dashboard/unified_dashboard.py")
    
    assert dashboard_file.exists(), "Dashboard file not found"
    
    result = subprocess.run(
        [sys.executable, "-m", "py_compile", str(dashboard_file)],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0, f"Syntax error in dashboard: {result.stderr}"


# Integration test (requires running dashboard)
@pytest.mark.integration
def test_dashboard_health_endpoint(dashboard_url):
    """
    Test health check functionality.
    
    This is a placeholder - in a real implementation, you might expose
    a health endpoint that returns JSON status.
    """
    # For now, we just check the main page loads
    try:
        response = requests.get(dashboard_url, timeout=10)
        assert response.status_code == 200
        # Future: Parse health status from response or dedicated endpoint
    except requests.exceptions.ConnectionError:
        pytest.skip("Dashboard not running")


# ML Overlay tests
def test_ml_prediction_service_imports():
    """Test that ML prediction service can be imported."""
    try:
        from main_production_system.dashboard.core.ml_prediction_service import (
            generate_price_predictions,
            prepare_prediction_overlay_data
        )
        assert True
    except ImportError as e:
        pytest.fail(f"ML prediction service import error: {e}")


def test_ensemble_breakdown_component_imports():
    """Test that ensemble breakdown component can be imported."""
    try:
        from main_production_system.dashboard.components.ensemble_breakdown import (
            render_ensemble_breakdown
        )
        assert True
    except ImportError as e:
        pytest.fail(f"Ensemble breakdown component import error: {e}")


def test_prediction_service_syntax():
    """Test that ML prediction service has no syntax errors."""
    prediction_service_file = Path("main_production_system/dashboard/core/ml_prediction_service.py")
    
    if prediction_service_file.exists():
        result = subprocess.run(
            [sys.executable, "-m", "py_compile", str(prediction_service_file)],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0, f"Syntax error in prediction service: {result.stderr}"
    else:
        pytest.skip("ML prediction service file not found")


def test_ensemble_breakdown_syntax():
    """Test that ensemble breakdown component has no syntax errors."""
    breakdown_file = Path("main_production_system/dashboard/components/ensemble_breakdown.py")
    
    if breakdown_file.exists():
        result = subprocess.run(
            [sys.executable, "-m", "py_compile", str(breakdown_file)],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0, f"Syntax error in ensemble breakdown: {result.stderr}"
    else:
        pytest.skip("Ensemble breakdown component file not found")


def test_trading_page_has_ml_imports():
    """Test that trading page has ML overlay imports."""
    trading_page_file = Path("main_production_system/dashboard/pages/trading_page.py")
    
    if trading_page_file.exists():
        with open(trading_page_file, 'r') as f:
            content = f.read()
            # Check for ML prediction imports
            assert "ml_prediction_service" in content or "ML_PREDICTIONS_AVAILABLE" in content, \
                "Trading page should import ML prediction service"
    else:
        pytest.skip("Trading page file not found")


@pytest.mark.integration
def test_ml_predictions_available():
    """Test that ML prediction service can be initialized (requires models)."""
    try:
        from main_production_system.dashboard.core.ml_prediction_service import (
            generate_price_predictions
        )
        # Just verify function exists and is callable
        assert callable(generate_price_predictions)
        assert True
    except ImportError:
        pytest.skip("ML prediction service not available")


if __name__ == "__main__":
    """
    Run tests directly with: python tests/test_dashboard_smoke.py
    """
    pytest.main([__file__, "-v"])
