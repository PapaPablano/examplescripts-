#!/usr/bin/env python3
"""
Test Enhanced Production System

This script tests the enhanced production monitoring system with real data.
"""

import logging
import pandas as pd
import numpy as np
from pathlib import Path
import sys
from datetime import datetime, timedelta

# Add the main production system to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'main_production_system'))

from monitoring.enhanced_production_monitor import EnhancedProductionMonitor
from test_regime_specific_validation import load_walk_forward_data

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_enhanced_production_monitor():
    """Test the enhanced production monitor with real data."""
    logger.info("Testing Enhanced Production Monitor")
    logger.info("=" * 60)
    
    # Initialize monitor
    monitor = EnhancedProductionMonitor()
    
    # Test with CRWD data
    ticker = "NASDAQ_CRWD"
    data_file = "walk-foward-csv/NASDAQ_CRWD, 120_057c1.csv"
    
    if not Path(data_file).exists():
        logger.error(f"Data file not found: {data_file}")
        return
    
    # Load data
    logger.info(f"Loading data for {ticker}...")
    df = load_walk_forward_data(ticker)
    
    if df.empty:
        logger.error(f"No data loaded for {ticker}")
        return
    
    logger.info(f"Loaded {len(df)} data points for {ticker}")
    
    # Run weekly revalidation
    logger.info("Running weekly revalidation...")
    results = monitor.weekly_revalidation(ticker, df)
    
    # Display results
    logger.info("\n" + "=" * 60)
    logger.info("VALIDATION RESULTS")
    logger.info("=" * 60)
    
    # Overall performance
    overall = results['performance']['overall']
    logger.info(f"Overall Performance:")
    logger.info(f"  Mean MAE: {overall['mean_mae']:.3f}")
    logger.info(f"  Mean Directional Accuracy: {overall['mean_directional_accuracy']:.1f}%")
    logger.info(f"  Total Windows: {overall['total_windows']}")
    
    # Regime-specific performance
    logger.info(f"\nRegime-Specific Performance:")
    for regime, perf in results['performance']['regime_specific'].items():
        logger.info(f"  {regime} Regime:")
        logger.info(f"    Windows: {perf['windows']}")
        logger.info(f"    Directional Accuracy: {perf['mean_directional_accuracy']:.1f}% ± {perf['std_directional_accuracy']:.1f}%")
        logger.info(f"    MAE: {perf['mean_mae']:.3f}")
    
    # Alerts
    if results['alerts']:
        logger.info(f"\nAlerts ({len(results['alerts'])}):")
        for alert in results['alerts']:
            logger.info(f"  [{alert['type']}] {alert['message']}")
    else:
        logger.info(f"\nAlerts: None")
    
    # Recommendations
    if results['recommendations']:
        logger.info(f"\nRecommendations ({len(results['recommendations'])}):")
        for rec in results['recommendations']:
            logger.info(f"  [{rec['priority']}] {rec['message']}")
    else:
        logger.info(f"\nRecommendations: None")
    
    # Save monitoring report
    report_file = monitor.save_monitoring_report(results)
    logger.info(f"\n✓ Monitoring report saved to: {report_file}")
    
    return results


def test_multiple_tickers():
    """Test the enhanced production monitor with multiple tickers."""
    logger.info("\n" + "=" * 60)
    logger.info("TESTING MULTIPLE TICKERS")
    logger.info("=" * 60)
    
    # Initialize monitor
    monitor = EnhancedProductionMonitor()
    
    # List of tickers to test
    tickers = [
        ("NASDAQ_CRWD", "walk-foward-csv/NASDAQ_CRWD, 120_057c1.csv"),
        ("NASDAQ_CLSK", "walk-foward-csv/NASDAQ_CLSK, 120_057c1.csv"),
        ("NASDAQ_SOFI", "walk-foward-csv/NASDAQ_SOFI, 120_057c1.csv"),
        ("NYSE_DIS", "walk-foward-csv/NYSE_DIS, 120_057c1.csv"),
        ("NYSE_TSM", "walk-foward-csv/NYSE_TSM, 120_057c1.csv"),
        ("NYSE_SMR", "walk-foward-csv/NYSE_SMR, 120_057c1.csv")
    ]
    
    all_results = []
    
    for ticker, data_file in tickers:
        if Path(data_file).exists():
            logger.info(f"\nTesting {ticker}...")
            
            try:
                # Load data
                df = load_walk_forward_data(ticker)
                
                if not df.empty and len(df) >= 100:
                    # Run validation
                    results = monitor.weekly_revalidation(ticker, df)
                    all_results.append(results)
                    
                    # Log summary
                    overall = results['performance']['overall']
                    logger.info(f"  ✓ {ticker}: {overall['mean_directional_accuracy']:.1f}% accuracy, {overall['total_windows']} windows")
                else:
                    logger.warning(f"  ⚠ {ticker}: Insufficient data ({len(df) if not df.empty else 0} samples)")
                    
            except Exception as e:
                logger.error(f"  ❌ {ticker}: Validation failed - {e}")
        else:
            logger.warning(f"  ⚠ {ticker}: Data file not found - {data_file}")
    
    # Summary
    if all_results:
        logger.info(f"\n" + "=" * 60)
        logger.info("SUMMARY - ALL TICKERS")
        logger.info("=" * 60)
        
        total_windows = sum(r['performance']['overall']['total_windows'] for r in all_results)
        avg_accuracy = np.mean([r['performance']['overall']['mean_directional_accuracy'] for r in all_results])
        avg_mae = np.mean([r['performance']['overall']['mean_mae'] for r in all_results])
        
        logger.info(f"Total Tickers Tested: {len(all_results)}")
        logger.info(f"Total Windows: {total_windows}")
        logger.info(f"Average Directional Accuracy: {avg_accuracy:.1f}%")
        logger.info(f"Average MAE: {avg_mae:.3f}")
        
        # Regime summary
        regime_summary = {}
        for results in all_results:
            for regime, perf in results['performance']['regime_specific'].items():
                if regime not in regime_summary:
                    regime_summary[regime] = {'windows': 0, 'accuracies': [], 'maes': []}
                regime_summary[regime]['windows'] += perf['windows']
                regime_summary[regime]['accuracies'].append(perf['mean_directional_accuracy'])
                regime_summary[regime]['maes'].append(perf['mean_mae'])
        
        logger.info(f"\nRegime Summary:")
        for regime, summary in regime_summary.items():
            if summary['windows'] > 0:
                avg_acc = np.mean(summary['accuracies'])
                avg_mae = np.mean(summary['maes'])
                logger.info(f"  {regime}: {avg_acc:.1f}% accuracy, {avg_mae:.3f} MAE, {summary['windows']} windows")
    
    return all_results


def main():
    """Main test function."""
    logger.info("Enhanced Production System Test")
    logger.info("=" * 60)
    
    try:
        # Test single ticker
        single_results = test_enhanced_production_monitor()
        
        # Test multiple tickers
        multiple_results = test_multiple_tickers()
        
        logger.info("\n" + "=" * 60)
        logger.info("✅ ENHANCED PRODUCTION SYSTEM TEST COMPLETE")
        logger.info("=" * 60)
        
        if single_results:
            logger.info("✓ Single ticker validation: PASSED")
        else:
            logger.warning("⚠ Single ticker validation: FAILED")
        
        if multiple_results:
            logger.info(f"✓ Multiple ticker validation: PASSED ({len(multiple_results)} tickers)")
        else:
            logger.warning("⚠ Multiple ticker validation: FAILED")
        
        logger.info("\nCheck monitoring_reports/ for detailed results and alerts.")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


if __name__ == "__main__":
    main()
