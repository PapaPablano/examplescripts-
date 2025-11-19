#!/usr/bin/env python3
"""
Validation script for dashboard_app.py
Checks syntax, imports, and basic structure without running Streamlit.
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def validate_syntax():
    """Check if dashboard_app.py has valid Python syntax."""
    print("🔍 Checking Python syntax...")
    dashboard_path = project_root / "scripts" / "dashboard_app.py"
    
    try:
        with open(dashboard_path, 'r') as f:
            code = f.read()
        compile(code, str(dashboard_path), 'exec')
        print("✅ Syntax validation passed")
        return True
    except SyntaxError as e:
        print(f"❌ Syntax error found: {e}")
        return False


def validate_imports():
    """Check if all required imports are available."""
    print("\n🔍 Checking imports...")
    required_packages = [
        ('streamlit', 'Streamlit UI framework'),
        ('pandas', 'Data manipulation'),
        ('numpy', 'Numerical operations'),
        ('plotly', 'Interactive charts'),
        ('scipy', 'Statistical functions'),
    ]
    
    all_ok = True
    for package, description in required_packages:
        try:
            __import__(package)
            print(f"✅ {package:20s} - {description}")
        except ImportError:
            print(f"❌ {package:20s} - MISSING ({description})")
            all_ok = False
    
    return all_ok


def validate_tab_functions():
    """Check if all tab render functions are defined."""
    print("\n🔍 Checking tab render functions...")
    dashboard_path = project_root / "scripts" / "dashboard_app.py"
    
    required_functions = [
        '_render_data_overview',
        '_render_technical_analysis',
        '_render_ml_predictions',
        '_render_arima_garch_forecast',
        '_render_model_validation',
        '_render_diagnostics',
        'render_performance_metrics',
    ]
    
    with open(dashboard_path, 'r') as f:
        content = f.read()
    
    all_ok = True
    for func in required_functions:
        if f"def {func}(" in content:
            print(f"✅ {func}")
        else:
            print(f"❌ {func} - NOT FOUND")
            all_ok = False
    
    return all_ok


def validate_helper_functions():
    """Check if key helper functions exist."""
    print("\n🔍 Checking helper functions...")
    dashboard_path = project_root / "scripts" / "dashboard_app.py"
    
    helper_functions = [
        '_plot_enhanced_predictions',
        '_plot_feature_importance',
        '_plot_forecast',
        'plot_garch_forecast_with_price_bands',
        'calculate_technical_indicators',
    ]
    
    with open(dashboard_path, 'r') as f:
        content = f.read()
    
    all_ok = True
    for func in helper_functions:
        if f"def {func}(" in content:
            print(f"✅ {func}")
        else:
            print(f"⚠️  {func} - NOT FOUND (may be optional)")
    
    return True  # Non-critical


def main():
    """Run all validation checks."""
    print("=" * 60)
    print("Dashboard Validation Script")
    print("=" * 60)
    
    results = []
    
    # Syntax check
    results.append(("Syntax", validate_syntax()))
    
    # Import check
    results.append(("Imports", validate_imports()))
    
    # Tab functions check
    results.append(("Tab Functions", validate_tab_functions()))
    
    # Helper functions check (informational only)
    validate_helper_functions()
    
    # Summary
    print("\n" + "=" * 60)
    print("VALIDATION SUMMARY")
    print("=" * 60)
    
    all_passed = all(result for _, result in results)
    
    for check_name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{check_name:20s}: {status}")
    
    print("=" * 60)
    
    if all_passed:
        print("✅ All critical validations passed!")
        print("\n💡 Next steps:")
        print("   1. Run pytest: .venv/bin/python -m pytest")
        print("   2. Launch dashboard: .venv/bin/python -m streamlit run scripts/dashboard_app.py")
        return 0
    else:
        print("❌ Some validations failed. Please review errors above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
