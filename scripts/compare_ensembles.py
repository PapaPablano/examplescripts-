#!/usr/bin/env python3
"""
Compare KDJ vs Advanced Ensembles

Runs walk-forward validation on both ensemble types side-by-side and provides
scientific comparison of performance improvements from advanced features.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import json
from datetime import datetime
import subprocess
import sys
import argparse


def run_walk_forward_validation(data_file: str, ticker: str, ensemble_type: str) -> dict:
    """
    Run walk-forward validation for a specific ensemble type.
    
    Args:
        data_file: Path to data file
        ticker: Stock ticker symbol
        ensemble_type: 'kdj' or 'advanced'
        
    Returns:
        Dictionary with validation results
    """
    print(f"\n{'='*80}")
    print(f"RUNNING WALK-FORWARD VALIDATION: {ensemble_type.upper()} ENSEMBLE")
    print(f"{'='*80}")
    
    # Run the walk-forward validation script
    cmd = [
        sys.executable, 
        "run_walk_forward_validation.py", 
        data_file, 
        ticker, 
        "--ensemble", 
        ensemble_type
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)  # 30 min timeout
        
        if result.returncode != 0:
            print(f"Error running {ensemble_type} validation:")
            print(result.stderr)
            return None
            
        # Find the latest results file
        results_dir = Path("validation_results")
        pattern = f"{ticker}_*_wfv_results.json"
        
        result_files = list(results_dir.glob(pattern))
        if not result_files:
            print(f"No results file found for {ticker}")
            return None
            
        # Get the most recent file
        latest_file = max(result_files, key=lambda x: x.stat().st_mtime)
        
        with open(latest_file, 'r') as f:
            results = json.load(f)
            
        print(f"✅ {ensemble_type.upper()} validation completed")
        print(f"   Results saved to: {latest_file}")
        
        return results
        
    except subprocess.TimeoutExpired:
        print(f"❌ {ensemble_type.upper()} validation timed out after 30 minutes")
        return None
    except Exception as e:
        print(f"❌ Error running {ensemble_type} validation: {e}")
        return None


def compare_results(kdj_results: dict, advanced_results: dict) -> dict:
    """
    Compare results between KDJ and Advanced ensembles.
    
    Args:
        kdj_results: Results from KDJ ensemble
        advanced_results: Results from Advanced ensemble
        
    Returns:
        Dictionary with comparison metrics
    """
    if not kdj_results or not advanced_results:
        return None
    
    comparison = {
        'timestamp': datetime.now().isoformat(),
        'kdj_results': kdj_results,
        'advanced_results': advanced_results,
        'improvements': {},
        'analysis': {}
    }
    
    # Key metrics comparison
    metrics = [
        'mean_directional_accuracy',
        'std_directional_accuracy', 
        'min_directional_accuracy',
        'max_directional_accuracy',
        'mean_mae',
        'std_mae',
        'mean_rmse',
        'std_rmse'
    ]
    
    for metric in metrics:
        kdj_val = kdj_results.get(metric, 0)
        adv_val = advanced_results.get(metric, 0)
        
        if metric.startswith('mean_directional_accuracy'):
            improvement = adv_val - kdj_val
            improvement_pct = (improvement / kdj_val) * 100 if kdj_val > 0 else 0
        else:
            improvement = adv_val - kdj_val
            improvement_pct = (improvement / kdj_val) * 100 if kdj_val > 0 else 0
            
        comparison['improvements'][metric] = {
            'kdj': kdj_val,
            'advanced': adv_val,
            'improvement': improvement,
            'improvement_pct': improvement_pct
        }
    
    # Performance assessment comparison
    kdj_passes = {
        'passes_54_accuracy_threshold': kdj_results.get('passes_54_accuracy_threshold', False),
        'passes_no_fold_below_48': kdj_results.get('passes_no_fold_below_48', False),
        'consistent_performance': kdj_results.get('consistent_performance', False),
        'tf_20_dominates': kdj_results.get('tf_20_dominates', False)
    }
    
    adv_passes = {
        'passes_54_accuracy_threshold': advanced_results.get('passes_54_accuracy_threshold', False),
        'passes_no_fold_below_48': advanced_results.get('passes_no_fold_below_48', False),
        'consistent_performance': advanced_results.get('consistent_performance', False),
        'tf_20_dominates': advanced_results.get('tf_20_dominates', False)
    }
    
    comparison['analysis']['criteria_comparison'] = {
        'kdj': kdj_passes,
        'advanced': adv_passes
    }
    
    # Overall assessment
    kdj_all_pass = all(kdj_passes.values())
    adv_all_pass = all(adv_passes.values())
    
    comparison['analysis']['overall_assessment'] = {
        'kdj_production_ready': kdj_all_pass,
        'advanced_production_ready': adv_all_pass,
        'advanced_better': adv_val > kdj_val,
        'recommendation': 'advanced' if adv_all_pass and adv_val > kdj_val else 'kdj'
    }
    
    return comparison


def print_comparison_summary(comparison: dict):
    """Print a comprehensive comparison summary."""
    
    print(f"\n{'='*80}")
    print("ENSEMBLE COMPARISON SUMMARY")
    print(f"{'='*80}")
    
    # Key metrics
    print(f"\n📊 PERFORMANCE METRICS:")
    print(f"{'Metric':<35} {'KDJ':<10} {'Advanced':<10} {'Improvement':<12} {'% Change':<10}")
    print(f"{'-'*80}")
    
    key_metrics = [
        ('mean_directional_accuracy', 'Accuracy (%)'),
        ('std_directional_accuracy', 'Std Dev (%)'),
        ('min_directional_accuracy', 'Min Accuracy (%)'),
        ('max_directional_accuracy', 'Max Accuracy (%)'),
        ('mean_mae', 'Mean MAE'),
        ('mean_rmse', 'Mean RMSE')
    ]
    
    for metric, label in key_metrics:
        if metric in comparison['improvements']:
            imp = comparison['improvements'][metric]
            print(f"{label:<35} {imp['kdj']:<10.2f} {imp['advanced']:<10.2f} "
                  f"{imp['improvement']:+.2f}{'':<8} {imp['improvement_pct']:+.1f}%")
    
    # Production readiness
    print(f"\n🎯 PRODUCTION READINESS:")
    kdj_criteria = comparison['analysis']['criteria_comparison']['kdj']
    adv_criteria = comparison['analysis']['criteria_comparison']['advanced']
    
    criteria = [
        ('passes_54_accuracy_threshold', '≥54% Accuracy'),
        ('passes_no_fold_below_48', 'No fold <48%'),
        ('consistent_performance', 'Std ≤8%'),
        ('tf_20_dominates', 'TF 20 Dominates')
    ]
    
    for criterion, label in criteria:
        kdj_status = "✅" if kdj_criteria[criterion] else "❌"
        adv_status = "✅" if adv_criteria[criterion] else "❌"
        print(f"  {label:<20} KDJ: {kdj_status}  Advanced: {adv_status}")
    
    # Overall recommendation
    overall = comparison['analysis']['overall_assessment']
    print(f"\n🏆 RECOMMENDATION:")
    print(f"  KDJ Production Ready: {'✅' if overall['kdj_production_ready'] else '❌'}")
    print(f"  Advanced Production Ready: {'✅' if overall['advanced_production_ready'] else '❌'}")
    print(f"  Advanced Better: {'✅' if overall['advanced_better'] else '❌'}")
    print(f"  Recommended: {overall['recommendation'].upper()}")
    
    # Improvement analysis
    accuracy_imp = comparison['improvements']['mean_directional_accuracy']['improvement']
    print(f"\n📈 IMPROVEMENT ANALYSIS:")
    print(f"  Accuracy Improvement: {accuracy_imp:+.2f} percentage points")
    
    if accuracy_imp >= 3.0:
        print(f"  🎉 SIGNIFICANT IMPROVEMENT: Advanced features add substantial value!")
    elif accuracy_imp >= 1.0:
        print(f"  ✅ MODERATE IMPROVEMENT: Advanced features provide measurable benefit")
    elif accuracy_imp >= 0:
        print(f"  ⚠️  MINIMAL IMPROVEMENT: Advanced features show slight benefit")
    else:
        print(f"  ❌ NEGATIVE IMPACT: Advanced features may be overfitting")
    
    print(f"{'='*80}")


def save_comparison_results(comparison: dict, ticker: str):
    """Save comparison results to file."""
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_file = f"validation_results/{ticker}_{timestamp}_ensemble_comparison.json"
    
    with open(results_file, 'w') as f:
        json.dump(comparison, f, indent=2)
    
    print(f"\n💾 Comparison results saved to: {results_file}")


def main():
    """Main execution function."""
    
    parser = argparse.ArgumentParser(description='Compare KDJ vs Advanced Ensembles')
    parser.add_argument('data_file', help='Path to data file (CSV)')
    parser.add_argument('ticker', help='Stock ticker symbol')
    parser.add_argument('--skip-kdj', action='store_true', 
                       help='Skip KDJ validation (use existing results)')
    parser.add_argument('--skip-advanced', action='store_true',
                       help='Skip Advanced validation (use existing results)')
    
    args = parser.parse_args()
    
    print("="*80)
    print("ENSEMBLE COMPARISON: KDJ vs ADVANCED")
    print("="*80)
    print(f"Data file: {args.data_file}")
    print(f"Ticker: {args.ticker}")
    print()
    
    # Run KDJ validation (unless skipped)
    kdj_results = None
    if not args.skip_kdj:
        kdj_results = run_walk_forward_validation(args.data_file, args.ticker, "kdj")
    else:
        print("⏭️  Skipping KDJ validation (using existing results)")
    
    # Run Advanced validation (unless skipped)
    advanced_results = None
    if not args.skip_advanced:
        advanced_results = run_walk_forward_validation(args.data_file, args.ticker, "advanced")
    else:
        print("⏭️  Skipping Advanced validation (using existing results)")
    
    # Compare results
    if kdj_results and advanced_results:
        comparison = compare_results(kdj_results, advanced_results)
        
        if comparison:
            print_comparison_summary(comparison)
            save_comparison_results(comparison, args.ticker)
        else:
            print("❌ Failed to compare results")
    else:
        print("❌ Missing results for comparison")
        if not kdj_results:
            print("   - KDJ results missing")
        if not advanced_results:
            print("   - Advanced results missing")


if __name__ == "__main__":
    main()
