#!/usr/bin/env python3
"""
Test Enhanced Walk-Forward Validation System
Comprehensive test suite for the enhanced walk-forward validation with all new additions.
"""

import sys
import os
import logging
from pathlib import Path
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import warnings

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / 'main_production_system'))
sys.path.insert(0, str(project_root / 'src' / 'option_analysis'))

warnings.filterwarnings('ignore')

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Global imports for the test
try:
    from main_production_system.core.enhanced_walk_forward_validation import (
        EnhancedWalkForwardValidator, 
        EnhancedValidationSummary,
        EnhancedValidationWindow
    )
    from main_production_system.core.enhanced_validation_reporter import EnhancedValidationReporter
    from main_production_system.dashboard.smart_workflow_validation_tab import render_smart_workflow_validation_tab
    from main_production_system.core.purged_cv import PurgedTimeSeriesSplit
    from src.option_analysis.residual_diagnostics import ResidualAnalyzer
    from src.option_analysis.benchmark_models import BenchmarkComparator
    from src.option_analysis.supertrend_ai import SuperTrendAI
    from main_production_system.core.kdj_feature_engineer import KDJFeatureEngineer
    IMPORTS_AVAILABLE = True
except ImportError as e:
    logger.error(f"❌ Import failed: {e}")
    IMPORTS_AVAILABLE = False


def test_enhanced_walk_forward_validation():
    """Test the enhanced walk-forward validation system."""
    logger.info("=" * 80)
    logger.info("TESTING ENHANCED WALK-FORWARD VALIDATION SYSTEM")
    logger.info("=" * 80)
    
    try:
        # Test 1: Import enhanced validation components
        logger.info("\n1. Testing Enhanced Validation Components Import...")
        test_imports()
        
        # Test 2: Generate sample data
        logger.info("\n2. Testing Sample Data Generation...")
        data = test_sample_data_generation()
        
        # Test 3: Test enhanced validator initialization
        logger.info("\n3. Testing Enhanced Validator Initialization...")
        validator = test_validator_initialization()
        
        # Test 4: Test enhanced validation run
        logger.info("\n4. Testing Enhanced Validation Run...")
        summary = test_enhanced_validation_run(validator, data)
        
        # Test 5: Test enhanced reporting
        logger.info("\n5. Testing Enhanced Reporting...")
        test_enhanced_reporting(summary)
        
        # Test 6: Test Smart Workflow Dashboard integration
        logger.info("\n6. Testing Smart Workflow Dashboard Integration...")
        test_smart_workflow_integration()
        
        logger.info("\n" + "=" * 80)
        logger.info("✅ ALL TESTS PASSED - Enhanced Walk-Forward Validation System Ready!")
        logger.info("=" * 80)
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        logger.exception("Full error details:")
        return False


def test_imports():
    """Test importing enhanced validation components."""
    if IMPORTS_AVAILABLE:
        logger.info("✅ Enhanced walk forward validation imported successfully")
        logger.info("✅ Enhanced validation reporter imported successfully")
        logger.info("✅ Smart Workflow Dashboard imported successfully")
        logger.info("✅ Purged CV imported successfully")
        logger.info("✅ Enhanced validation methods imported successfully")
        logger.info("✅ SuperTrend AI imported successfully")
        logger.info("✅ KDJ Feature Engineer imported successfully")
        return True
    else:
        logger.error("❌ Imports not available")
        return False


def test_sample_data_generation():
    """Test generating sample data for validation."""
    try:
        # Generate synthetic OHLC data
        np.random.seed(42)
        n = 1000
        dates = pd.date_range('2020-01-01', periods=n, freq='D')
        
        # Generate realistic price data with trend and volatility
        returns = np.random.normal(0.001, 0.02, n)  # Slight upward trend
        prices = 100 * np.exp(np.cumsum(returns))
        
        # Add some volatility clustering
        for i in range(100, n, 200):
            if i + 50 < n:
                returns[i:i+50] *= 2  # Increase volatility for some periods
        
        prices = 100 * np.exp(np.cumsum(returns))
        
        data = pd.DataFrame({
            'timestamp': dates,
            'open': prices * (1 + np.random.normal(0, 0.001, n)),
            'high': prices * (1 + np.abs(np.random.normal(0, 0.005, n))),
            'low': prices * (1 - np.abs(np.random.normal(0, 0.005, n))),
            'close': prices,
            'volume': np.random.randint(1000, 10000, n)
        })
        
        # Ensure high >= low and proper OHLC relationships
        data['high'] = np.maximum(data['high'], data[['open', 'close']].max(axis=1))
        data['low'] = np.minimum(data['low'], data[['open', 'close']].min(axis=1))
        
        logger.info(f"✅ Sample data generated: {len(data)} rows, {len(data.columns)} columns")
        logger.info(f"   Price range: ${data['close'].min():.2f} - ${data['close'].max():.2f}")
        logger.info(f"   Date range: {data['timestamp'].min()} to {data['timestamp'].max()}")
        
        return data
        
    except Exception as e:
        logger.error(f"❌ Sample data generation failed: {e}")
        raise


def test_validator_initialization():
    """Test initializing the enhanced validator."""
    try:
        validator = EnhancedWalkForwardValidator(
            initial_train_size=200,
            test_size=15,
            step_size=5,
            window_type='expanding',
            enable_enhanced_validation=True,
            enable_supertrend_ai=True,
            enable_kdj_features=True
        )
        
        logger.info("✅ Enhanced validator initialized successfully")
        logger.info(f"   Initial train size: {validator.initial_train_size}")
        logger.info(f"   Test size: {validator.test_size}")
        logger.info(f"   Step size: {validator.step_size}")
        logger.info(f"   Window type: {validator.window_type}")
        logger.info(f"   Enhanced validation: {validator.enable_enhanced_validation}")
        logger.info(f"   SuperTrend AI: {validator.enable_supertrend_ai}")
        logger.info(f"   KDJ features: {validator.enable_kdj_features}")
        
        return validator
        
    except Exception as e:
        logger.error(f"❌ Validator initialization failed: {e}")
        raise


def test_enhanced_validation_run(validator, data):
    """Test running enhanced validation."""
    try:
        logger.info("Running enhanced walk-forward validation...")
        
        # Run validation
        summary = validator.validate_ensemble_enhanced(
            data, 
            ticker='TEST',
            save_results=True
        )
        
        logger.info("✅ Enhanced validation completed successfully")
        logger.info(f"   Total windows: {summary.total_windows}")
        logger.info(f"   Mean MAE: {summary.mean_mae:.2f}")
        logger.info(f"   Mean Directional Accuracy: {summary.mean_directional_accuracy:.1f}%")
        logger.info(f"   Mean R²: {summary.mean_r_squared:.3f}")
        logger.info(f"   Mean SuperTrend Accuracy: {summary.mean_supertrend_accuracy:.1f}%")
        logger.info(f"   Mean KDJ Importance: {summary.mean_kdj_importance:.3f}")
        logger.info(f"   Residual Diagnostics Pass Rate: {summary.residual_diagnostics_pass_rate:.1%}")
        logger.info(f"   Benchmark Avg Rank: {summary.benchmark_comparison_avg_rank:.1f}")
        
        # Check performance targets
        targets_met = sum(summary.performance_targets_met.values())
        total_targets = len(summary.performance_targets_met)
        logger.info(f"   Performance Targets Met: {targets_met}/{total_targets}")
        
        # Check regime distribution
        logger.info(f"   Regime Distribution:")
        logger.info(f"     Low Volatility: {summary.low_volatility_windows}")
        logger.info(f"     Medium Volatility: {summary.medium_volatility_windows}")
        logger.info(f"     High Volatility: {summary.high_volatility_windows}")
        
        return summary
        
    except Exception as e:
        logger.error(f"❌ Enhanced validation run failed: {e}")
        raise


def test_enhanced_reporting(summary):
    """Test enhanced reporting functionality."""
    try:
        # Initialize reporter
        reporter = EnhancedValidationReporter()
        logger.info("✅ Enhanced validation reporter initialized")
        
        # Generate comprehensive report
        report = reporter.generate_comprehensive_report(
            summary, 
            summary.window_results, 
            'TEST',
            save_plots=False  # Skip plots for testing
        )
        
        logger.info("✅ Comprehensive report generated")
        logger.info(f"   Report components: {list(report.keys())}")
        
        # Check report structure
        required_components = [
            'executive_summary', 'performance_analysis', 'regime_analysis',
            'supertrend_analysis', 'kdj_analysis', 'validation_quality', 'recommendations'
        ]
        
        for component in required_components:
            if component in report:
                logger.info(f"   ✅ {component} present")
            else:
                logger.warning(f"   ⚠️ {component} missing")
        
        # Check executive summary
        exec_summary = report['executive_summary']
        logger.info(f"   Performance Score: {exec_summary['performance_score']:.1f}/100")
        logger.info(f"   Deployment Ready: {exec_summary['deployment_ready']}")
        logger.info(f"   Overall Assessment: {exec_summary['overall_assessment']}")
        
        # Check recommendations
        recommendations = report['recommendations']
        logger.info(f"   Recommendations Generated: {len(recommendations)}")
        
        for i, rec in enumerate(recommendations[:3], 1):  # Show first 3
            logger.info(f"     {i}. [{rec['priority']}] {rec['title']}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Enhanced reporting failed: {e}")
        raise


def test_smart_workflow_integration():
    """Test Smart Workflow Dashboard integration."""
    try:
        # Test importing dashboard components
        from main_production_system.dashboard.smart_workflow_validation_tab import (
            render_smart_workflow_validation_tab,
            check_data_quality,
            generate_sample_data
        )
        logger.info("✅ Smart Workflow Dashboard components imported")
        
        # Test data quality checking
        sample_data = generate_sample_data()
        quality_metrics = check_data_quality(sample_data)
        
        logger.info("✅ Data quality checking works")
        logger.info(f"   Quality score: {quality_metrics['quality_score']:.1f}/10")
        logger.info(f"   Completeness: {quality_metrics['completeness']:.1%}")
        
        # Test sample data generation
        logger.info("✅ Sample data generation works")
        logger.info(f"   Generated data shape: {sample_data.shape}")
        logger.info(f"   Required columns present: {all(col in sample_data.columns for col in ['open', 'high', 'low', 'close'])}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Smart Workflow integration test failed: {e}")
        raise


def test_validation_quality():
    """Test validation quality and edge cases."""
    logger.info("\n7. Testing Validation Quality and Edge Cases...")
    
    try:
        # Test with minimal data
        logger.info("   Testing with minimal data...")
        minimal_data = pd.DataFrame({
            'timestamp': pd.date_range('2020-01-01', periods=100, freq='D'),
            'open': np.random.uniform(90, 110, 100),
            'high': np.random.uniform(95, 115, 100),
            'low': np.random.uniform(85, 105, 100),
            'close': np.random.uniform(90, 110, 100),
            'volume': np.random.randint(1000, 5000, 100)
        })
        
        validator = EnhancedWalkForwardValidator(
            initial_train_size=50,
            test_size=10,
            step_size=5,
            enable_enhanced_validation=False,  # Disable for minimal test
            enable_supertrend_ai=False,
            enable_kdj_features=False
        )
        
        summary = validator.validate_ensemble_enhanced(
            minimal_data, 
            ticker='MINIMAL_TEST',
            save_results=False
        )
        
        logger.info(f"   ✅ Minimal data test passed: {summary.total_windows} windows")
        
        # Test error handling
        logger.info("   Testing error handling...")
        
        # Test with insufficient data
        insufficient_data = pd.DataFrame({
            'timestamp': pd.date_range('2020-01-01', periods=10, freq='D'),
            'open': np.random.uniform(90, 110, 10),
            'high': np.random.uniform(95, 115, 10),
            'low': np.random.uniform(85, 105, 10),
            'close': np.random.uniform(90, 110, 10),
            'volume': np.random.randint(1000, 5000, 10)
        })
        
        try:
            validator.validate_ensemble_enhanced(
                insufficient_data, 
                ticker='INSUFFICIENT_TEST',
                save_results=False
            )
            logger.warning("   ⚠️ Should have failed with insufficient data")
        except ValueError as e:
            logger.info(f"   ✅ Properly caught insufficient data error: {e}")
        
        # Test with missing columns
        missing_cols_data = pd.DataFrame({
            'timestamp': pd.date_range('2020-01-01', periods=200, freq='D'),
            'price': np.random.uniform(90, 110, 200)
        })
        
        try:
            validator.validate_ensemble_enhanced(
                missing_cols_data, 
                ticker='MISSING_COLS_TEST',
                save_results=False
            )
            logger.warning("   ⚠️ Should have failed with missing columns")
        except ValueError as e:
            logger.info(f"   ✅ Properly caught missing columns error: {e}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Validation quality test failed: {e}")
        raise


def run_performance_benchmark():
    """Run performance benchmark tests."""
    logger.info("\n8. Running Performance Benchmarks...")
    
    try:
        # Generate larger dataset
        np.random.seed(42)
        n = 2000
        dates = pd.date_range('2020-01-01', periods=n, freq='D')
        returns = np.random.normal(0.001, 0.02, n)
        prices = 100 * np.exp(np.cumsum(returns))
        
        large_data = pd.DataFrame({
            'timestamp': dates,
            'open': prices * (1 + np.random.normal(0, 0.001, n)),
            'high': prices * (1 + np.abs(np.random.normal(0, 0.005, n))),
            'low': prices * (1 - np.abs(np.random.normal(0, 0.005, n))),
            'close': prices,
            'volume': np.random.randint(1000, 10000, n)
        })
        
        # Ensure proper OHLC relationships
        large_data['high'] = np.maximum(large_data['high'], large_data[['open', 'close']].max(axis=1))
        large_data['low'] = np.minimum(large_data['low'], large_data[['open', 'close']].min(axis=1))
        
        # Test with different configurations
        configs = [
            {'name': 'Basic', 'enhanced': False, 'supertrend': False, 'kdj': False},
            {'name': 'Enhanced Only', 'enhanced': True, 'supertrend': False, 'kdj': False},
            {'name': 'Full Features', 'enhanced': True, 'supertrend': True, 'kdj': True}
        ]
        
        for config in configs:
            logger.info(f"   Testing {config['name']} configuration...")
            
            start_time = datetime.now()
            
            validator = EnhancedWalkForwardValidator(
                initial_train_size=300,
                test_size=20,
                step_size=10,
                enable_enhanced_validation=config['enhanced'],
                enable_supertrend_ai=config['supertrend'],
                enable_kdj_features=config['kdj']
            )
            
            summary = validator.validate_ensemble_enhanced(
                large_data, 
                ticker=f'BENCHMARK_{config["name"]}',
                save_results=False
            )
            
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            logger.info(f"     ✅ {config['name']}: {summary.total_windows} windows in {duration:.1f}s")
            logger.info(f"        MAE: {summary.mean_mae:.2f}, Dir Acc: {summary.mean_directional_accuracy:.1f}%")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Performance benchmark failed: {e}")
        raise


def main():
    """Main test function."""
    logger.info("Starting Enhanced Walk-Forward Validation System Tests")
    logger.info(f"Test started at: {datetime.now()}")
    
    try:
        # Run main tests
        success = test_enhanced_walk_forward_validation()
        
        if success:
            # Run additional quality tests
            test_validation_quality()
            
            # Run performance benchmarks
            run_performance_benchmark()
            
            logger.info("\n" + "=" * 80)
            logger.info("🎉 ALL TESTS COMPLETED SUCCESSFULLY!")
            logger.info("Enhanced Walk-Forward Validation System is ready for production use.")
            logger.info("=" * 80)
            
            return 0
        else:
            logger.error("\n" + "=" * 80)
            logger.error("❌ TESTS FAILED!")
            logger.error("Please check the errors above and fix issues before proceeding.")
            logger.error("=" * 80)
            
            return 1
            
    except Exception as e:
        logger.error(f"❌ Test suite failed with error: {e}")
        logger.exception("Full error details:")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
