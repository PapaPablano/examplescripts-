#!/usr/bin/env python3
"""
Validate HIGH regime performance discrepancy between Phase 3 and Phase 4.
Test HIGH regime model on both CLSK and CRWD to isolate the issue.
"""

import sys
import os
import json
import pandas as pd
import numpy as np
from pathlib import Path

# Add the main production system to path
sys.path.append('/Users/ericpeterson/ml_analysis_platform/main_production_system')

from core.walk_forward_validation import WalkForwardValidator
from core.regime_specific_ensemble import RegimeSpecificEnsemble

def validate_high_regime_performance():
    """
    Test HIGH regime model on both CLSK and CRWD to isolate issue.
    """
    print("🔍 HIGH Regime Performance Validation")
    print("=" * 50)
    
    results = {}
    
    # Test CLSK HIGH regime (Phase 3 dataset)
    print("\n📊 Testing CLSK HIGH Regime (Phase 3)...")
    try:
        clsk_results = test_on_clsk_high_regime()
        results['CLSK_high_windows'] = clsk_results
        print(f"✅ CLSK HIGH regime accuracy: {clsk_results['directional_accuracy']:.1f}%")
        print(f"   Sample size: {clsk_results['high_windows']} windows")
    except Exception as e:
        print(f"❌ CLSK test failed: {e}")
        results['CLSK_high_windows'] = None
    
    # Test CRWD HIGH regime (Phase 4 dataset)
    print("\n📊 Testing CRWD HIGH Regime (Phase 4)...")
    try:
        crwd_results = test_on_crwd_high_regime()
        results['CRWD_high_windows'] = crwd_results
        print(f"✅ CRWD HIGH regime accuracy: {crwd_results['directional_accuracy']:.1f}%")
        print(f"   Sample size: {crwd_results['high_windows']} windows")
    except Exception as e:
        print(f"❌ CRWD test failed: {e}")
        results['CRWD_high_windows'] = None
    
    # Analysis
    print("\n🎯 Analysis:")
    if results['CLSK_high_windows'] and results['CRWD_high_windows']:
        clsk_acc = results['CLSK_high_windows']['directional_accuracy']
        crwd_acc = results['CRWD_high_windows']['directional_accuracy']
        clsk_windows = results['CLSK_high_windows']['high_windows']
        crwd_windows = results['CRWD_high_windows']['high_windows']
        
        print(f"   CLSK HIGH accuracy: {clsk_acc:.1f}% ({clsk_windows} windows)")
        print(f"   CRWD HIGH accuracy: {crwd_acc:.1f}% ({crwd_windows} windows)")
        print(f"   Accuracy difference: {clsk_acc - crwd_acc:.1f} points")
        if crwd_windows > 0:
            print(f"   Sample size ratio: {clsk_windows / crwd_windows:.1f}x more CLSK windows")
        else:
            print(f"   Sample size ratio: CRWD has no HIGH regime windows")
        
        if clsk_acc > 58 and crwd_acc < 50:
            print("\n✅ Phase 3 result valid; CRWD HIGH regime needs separate training")
            print("   Recommendation: Expand CRWD HIGH regime training with multi-stock approach")
        elif clsk_windows > crwd_windows * 5:
            print("\n⚠️  Statistical noise likely - CRWD has insufficient HIGH regime samples")
            print("   Recommendation: Use shorter step_size or combine multiple stocks")
        else:
            print("\n⚠️  Phase 3 result may have been overfitted or contain errors")
            print("   Recommendation: Investigate data leakage in Phase 3")
    
    # Save results
    output_file = '/Users/ericpeterson/ml_analysis_platform/validation_results/high_regime_validation.json'
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"\n💾 Results saved to: {output_file}")
    return results

def test_on_clsk_high_regime():
    """Test HIGH regime model on CLSK data."""
    validator = WalkForwardValidator()
    
    # Load CLSK data
    clsk_data = pd.read_csv('/Users/ericpeterson/ml_analysis_platform/NASDAQ_CLSK, 240_93e30.csv')
    
    # Run validation focusing on HIGH regime
    results = validator.validate_ensemble(
        data=clsk_data,
        ticker='NASDAQ_CLSK'
    )
    
    # Extract HIGH regime performance
    high_windows = results.high_windows
    total_windows = results.total_windows
    mean_mae = results.mean_mae
    
    # Calculate HIGH regime directional accuracy from window results
    high_windows_data = [w for w in results.window_results if w.get('volatility_regime') == 'HIGH']
    
    if high_windows_data:
        directional_accuracy = np.mean([w['directional_accuracy'] for w in high_windows_data])
    else:
        directional_accuracy = 0
    
    return {
        'directional_accuracy': directional_accuracy,
        'high_windows': high_windows,
        'total_windows': total_windows,
        'mean_mae': mean_mae
    }

def test_on_crwd_high_regime():
    """Test HIGH regime model on CRWD data."""
    validator = WalkForwardValidator()
    
    # Load CRWD data
    crwd_data = pd.read_csv('/Users/ericpeterson/ml_analysis_platform/NASDAQ_CRWD, 240_b046e.csv')
    
    # Run validation focusing on HIGH regime
    results = validator.validate_ensemble(
        data=crwd_data,
        ticker='NASDAQ_CRWD'
    )
    
    # Extract HIGH regime performance
    high_windows = results.high_windows
    total_windows = results.total_windows
    mean_mae = results.mean_mae
    
    # Calculate HIGH regime directional accuracy from window results
    high_windows_data = [w for w in results.window_results if w.get('volatility_regime') == 'HIGH']
    
    if high_windows_data:
        directional_accuracy = np.mean([w['directional_accuracy'] for w in high_windows_data])
    else:
        directional_accuracy = 0
    
    return {
        'directional_accuracy': directional_accuracy,
        'high_windows': high_windows,
        'total_windows': total_windows,
        'mean_mae': mean_mae
    }

def expand_high_regime_training():
    """
    Artificially increase HIGH regime windows by:
    1. Using shorter step_size (e.g., 3 days instead of 5)
    2. Training on multiple stocks' HIGH regimes combined
    """
    print("\n🚀 Expanding HIGH Regime Training")
    print("=" * 40)
    
    high_regime_data = []
    tickers = ['CRWD', 'CLSK', 'SMR', 'SOFI']
    
    for ticker in tickers:
        try:
            print(f"📈 Loading {ticker} data...")
            if ticker == 'CRWD':
                data = pd.read_csv('/Users/ericpeterson/ml_analysis_platform/NASDAQ_CRWD, 240_b046e.csv')
            elif ticker == 'CLSK':
                data = pd.read_csv('/Users/ericpeterson/ml_analysis_platform/NASDAQ_CLSK, 240_93e30.csv')
            elif ticker == 'SMR':
                data = pd.read_csv('/Users/ericpeterson/ml_analysis_platform/walk-foward-csv/NYSE_SMR, 120_a9dcb.csv')
            elif ticker == 'SOFI':
                data = pd.read_csv('/Users/ericpeterson/ml_analysis_platform/walk-foward-csv/NASDAQ_SOFI, 240_70e2c.csv')
            
            # Extract HIGH regime windows
            validator = WalkForwardValidator(step_size=3, initial_train_size=150)
            results = validator.validate_ensemble(
                data=data,
                ticker=f'NASDAQ_{ticker}'
            )
            
            high_windows = results.high_windows
            print(f"   Found {high_windows} HIGH regime windows")
            
            if high_windows > 0:
                high_regime_data.append({
                    'ticker': ticker,
                    'data': data,
                    'high_windows': high_windows
                })
                
        except Exception as e:
            print(f"   ⚠️  Failed to load {ticker}: {e}")
    
    if high_regime_data:
        print(f"\n✅ Combined HIGH regime data from {len(high_regime_data)} stocks")
        total_high_windows = sum(item['high_windows'] for item in high_regime_data)
        print(f"   Total HIGH regime windows: {total_high_windows}")
        
        # Train unified HIGH regime model
        print("\n🤖 Training unified HIGH regime model...")
        ensemble = RegimeSpecificEnsemble()
        
        # This would train a model specifically for HIGH regime
        # using combined data from multiple stocks
        print("   Model training would be implemented here...")
        
        return {
            'total_high_windows': total_high_windows,
            'stocks_used': len(high_regime_data),
            'expected_improvement': '15-20 HIGH regime windows → more robust model'
        }
    else:
        print("❌ No HIGH regime data found")
        return None

if __name__ == "__main__":
    print("🎯 HIGH Regime Performance Validation & Optimization")
    print("=" * 60)
    
    # Step 1: Validate the discrepancy
    validation_results = validate_high_regime_performance()
    
    # Step 2: Expand HIGH regime training
    expansion_results = expand_high_regime_training()
    
    print("\n🎉 Validation Complete!")
    print("Next steps:")
    print("1. Review validation results")
    print("2. Implement multi-asset production system")
    print("3. Create regime transition features")
    print("4. Deploy shadow mode testing")
