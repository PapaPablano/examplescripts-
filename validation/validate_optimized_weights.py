#!/usr/bin/env python3
"""
Validate Optimized Ensemble Weights

Quick validation script to ensure optimized weights are working correctly.
"""

import pandas as pd
import numpy as np
from multi_timeframe_ensemble import MultiTimeframeEnsemble

def validate_optimized_weights():
    """Validate that optimized weights are being used correctly."""
    print("Validating Optimized Ensemble Weights...")
    
    # Create test data
    np.random.seed(42)
    data = pd.DataFrame({
        'tf_5_feature': np.random.randn(100),
        'tf_20_feature': np.random.randn(100),
        'tf_50_feature': np.random.randn(100),
        'tf_200_feature': np.random.randn(100),
        'target': np.random.randn(100) * 0.01
    })
    
    # Initialize ensemble
    ensemble = MultiTimeframeEnsemble()
    
    # Check if optimal weights are loaded
    weights = ensemble.weight_manager.optimal_weights
    print(f"\nLoaded optimal weights:")
    for tf, weight in sorted(weights.items()):
        print(f"  TF {tf:3d}: {weight:.4f} ({weight*100:.1f}%)")
    
    # Test prediction with optimal weights
    try:
        result = ensemble.predict(data, method='optimal', return_details=True)
        print(f"\nPrediction successful!")
        print(f"Ensemble prediction: {result['ensemble_prediction']:.6f}")
        print(f"Weights used: {result['weights']}")
        
        # Verify TF 20 dominance
        tf20_weight = result['weights'].get(20, 0)
        if tf20_weight > 0.4:  # Should be around 48%
            print(f"✅ TF 20 dominance confirmed: {tf20_weight:.1%}")
        else:
            print(f"❌ TF 20 weight too low: {tf20_weight:.1%}")
            
    except Exception as e:
        print(f"❌ Prediction failed: {e}")
    
    print("\nValidation complete!")

if __name__ == "__main__":
    validate_optimized_weights()
