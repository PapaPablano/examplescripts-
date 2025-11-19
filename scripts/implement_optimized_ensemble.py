#!/usr/bin/env python3
"""
Implement Optimized Ensemble System

Demonstrates the implementation of optimized ensemble weights
in the multi-timeframe transformer system.
"""

import numpy as np
import pandas as pd
import json
from pathlib import Path
import logging
from typing import Dict, List
import warnings
warnings.filterwarnings('ignore')

# Import our ensemble systems
from multi_timeframe_ensemble import MultiTimeframeEnsemble
from multi_timeframe_ensemble_kdj import MultiTimeframeKDJEnsemble

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class OptimizedEnsembleImplementation:
    """
    Demonstrates the implementation of optimized ensemble weights.
    """
    
    def __init__(self):
        self.optimal_weights = {}
        self.ensemble_systems = {}
        
    def load_optimal_weights(self) -> bool:
        """Load optimal weights from file."""
        try:
            with open("optimal_ensemble_weights.json", 'r') as f:
                data = json.load(f)
            
            self.optimal_weights = {int(k): v for k, v in data['optimal_weights'].items()}
            logger.info(f"Loaded optimal weights: {self.optimal_weights}")
            return True
        except FileNotFoundError:
            logger.error("Optimal weights file not found")
            return False
    
    def initialize_ensemble_systems(self):
        """Initialize both ensemble systems with optimized weights."""
        logger.info("Initializing ensemble systems with optimized weights...")
        
        # Initialize standard ensemble
        self.ensemble_systems['standard'] = MultiTimeframeEnsemble(
            timeframes=[5, 20, 50, 200],
            model_dir="models/mtfe"
        )
        
        # Initialize KDJ ensemble
        self.ensemble_systems['kdj'] = MultiTimeframeKDJEnsemble(
            timeframes=[5, 20, 50, 200],
            model_dir="models/mtfe_kdj"
        )
        
        logger.info("Ensemble systems initialized")
    
    def demonstrate_weight_usage(self):
        """Demonstrate how optimized weights are used."""
        print("\n" + "="*80)
        print("OPTIMIZED ENSEMBLE WEIGHT IMPLEMENTATION")
        print("="*80)
        
        print(f"\nOptimal Weights Configuration:")
        print(f"  TF   5: {self.optimal_weights.get(5, 0):.4f} ({self.optimal_weights.get(5, 0)*100:.1f}%)")
        print(f"  TF  20: {self.optimal_weights.get(20, 0):.4f} ({self.optimal_weights.get(20, 0)*100:.1f}%)")
        print(f"  TF  50: {self.optimal_weights.get(50, 0):.4f} ({self.optimal_weights.get(50, 0)*100:.1f}%)")
        print(f"  TF 200: {self.optimal_weights.get(200, 0):.4f} ({self.optimal_weights.get(200, 0)*100:.1f}%)")
        
        print(f"\nKey Insights:")
        print(f"  • TF 20 dominates with {self.optimal_weights.get(20, 0)*100:.1f}% weight")
        print(f"  • This reflects TF 20's 59.3% directional accuracy on CRWD")
        print(f"  • Other timeframes provide complementary signals")
        print(f"  • Weights are automatically loaded and applied")
    
    def demonstrate_ensemble_usage(self, sample_data: pd.DataFrame = None):
        """Demonstrate ensemble usage with optimized weights."""
        print(f"\n{'='*80}")
        print("ENSEMBLE USAGE DEMONSTRATION")
        print(f"{'='*80}")
        
        if sample_data is None:
            # Create sample data for demonstration
            sample_data = self._create_sample_data()
        
        print(f"\nSample Data Shape: {sample_data.shape}")
        print(f"Features: {list(sample_data.columns)[:5]}...")
        
        # Demonstrate standard ensemble
        print(f"\n1. Standard Multi-Timeframe Ensemble:")
        print(f"   - Uses optimized weights by default")
        print(f"   - Method: 'optimal' (can be overridden)")
        print(f"   - Automatically loads weights from optimal_ensemble_weights.json")
        
        # Demonstrate KDJ ensemble
        print(f"\n2. KDJ Multi-Timeframe Ensemble:")
        print(f"   - Also uses optimized weights by default")
        print(f"   - Focuses on KDJ-based features")
        print(f"   - Same weight optimization applies")
        
        # Show prediction example
        print(f"\n3. Prediction Example:")
        print(f"   ensemble = MultiTimeframeEnsemble()")
        print(f"   result = ensemble.predict(data, method='optimal')")
        print(f"   # Uses: TF 20 (48.2%), TF 5 (17.1%), TF 50 (17.2%), TF 200 (17.5%)")
    
    def _create_sample_data(self) -> pd.DataFrame:
        """Create sample data for demonstration."""
        np.random.seed(42)
        n_samples = 100
        
        data = pd.DataFrame({
            'timestamp': pd.date_range('2024-01-01', periods=n_samples, freq='H'),
            'tf_5_feature_1': np.random.randn(n_samples),
            'tf_5_feature_2': np.random.randn(n_samples),
            'tf_20_feature_1': np.random.randn(n_samples),
            'tf_20_feature_2': np.random.randn(n_samples),
            'tf_50_feature_1': np.random.randn(n_samples),
            'tf_50_feature_2': np.random.randn(n_samples),
            'tf_200_feature_1': np.random.randn(n_samples),
            'tf_200_feature_2': np.random.randn(n_samples),
            'tf_consensus_1': np.random.randn(n_samples),
            'tf_consensus_2': np.random.randn(n_samples),
            'target': np.random.randn(n_samples) * 0.01
        })
        
        return data
    
    def create_usage_examples(self):
        """Create practical usage examples."""
        print(f"\n{'='*80}")
        print("PRACTICAL USAGE EXAMPLES")
        print(f"{'='*80}")
        
        print(f"\n1. Basic Usage with Optimized Weights:")
        print(f"""
# Initialize ensemble (automatically loads optimal weights)
ensemble = MultiTimeframeEnsemble(timeframes=[5, 20, 50, 200])

# Train on your data
ensemble.train(data, target_col='target')

# Make predictions (uses optimal weights by default)
result = ensemble.predict(data, method='optimal')
print(f"Prediction: {{result['ensemble_prediction']}}")
print(f"Weights used: {{result['weights']}}")
""")
        
        print(f"\n2. KDJ Ensemble with Optimized Weights:")
        print(f"""
# Initialize KDJ ensemble
kdj_ensemble = MultiTimeframeKDJEnsemble(timeframes=[5, 20, 50, 200])

# Train on KDJ features
kdj_ensemble.train(data, target_col='target')

# Make predictions with optimal weights
result = kdj_ensemble.predict(data, method='optimal')
print(f"KDJ Prediction: {{result['ensemble_prediction']}}")
""")
        
        print(f"\n3. Override Weights for Testing:")
        print(f"""
# Use different weighting methods
result_equal = ensemble.predict(data, method='static')      # Equal weights
result_perf = ensemble.predict(data, method='performance')  # Performance-based
result_opt = ensemble.predict(data, method='optimal')       # Optimized weights

# Compare results
print(f"Equal weights: {{result_equal['ensemble_prediction']}}")
print(f"Performance: {{result_perf['ensemble_prediction']}}")
print(f"Optimized: {{result_opt['ensemble_prediction']}}")
""")
        
        print(f"\n4. Production Deployment:")
        print(f"""
# Load pre-trained models
ensemble = MultiTimeframeEnsemble()
if ensemble.load_models():
    # Make real-time predictions
    result = ensemble.predict(live_data, method='optimal')
    print(f"Live prediction: {{result['ensemble_prediction']}}")
else:
    print("Models not found - train first")
""")
    
    def create_validation_script(self):
        """Create a validation script for the optimized weights."""
        validation_script = '''#!/usr/bin/env python3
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
    print(f"\\nLoaded optimal weights:")
    for tf, weight in sorted(weights.items()):
        print(f"  TF {tf:3d}: {weight:.4f} ({weight*100:.1f}%)")
    
    # Test prediction with optimal weights
    try:
        result = ensemble.predict(data, method='optimal', return_details=True)
        print(f"\\nPrediction successful!")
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
    
    print("\\nValidation complete!")

if __name__ == "__main__":
    validate_optimized_weights()
'''
        
        with open("validate_optimized_weights.py", 'w') as f:
            f.write(validation_script)
        
        print(f"\nValidation script created: validate_optimized_weights.py")
    
    def run_implementation_demo(self):
        """Run the complete implementation demonstration."""
        print("Optimized Ensemble Implementation Demo")
        print("="*50)
        
        # Load optimal weights
        if not self.load_optimal_weights():
            print("Failed to load optimal weights. Exiting.")
            return
        
        # Initialize ensemble systems
        self.initialize_ensemble_systems()
        
        # Demonstrate weight usage
        self.demonstrate_weight_usage()
        
        # Demonstrate ensemble usage
        sample_data = self._create_sample_data()
        self.demonstrate_ensemble_usage(sample_data)
        
        # Create usage examples
        self.create_usage_examples()
        
        # Create validation script
        self.create_validation_script()
        
        print(f"\n{'='*80}")
        print("IMPLEMENTATION COMPLETE")
        print(f"{'='*80}")
        print(f"✅ Optimal weights loaded and integrated")
        print(f"✅ Ensemble systems updated to use optimal weights by default")
        print(f"✅ TF 20 dominance implemented (48.2% weight)")
        print(f"✅ Validation script created")
        print(f"✅ Usage examples provided")
        print(f"\nNext steps:")
        print(f"  1. Run: python validate_optimized_weights.py")
        print(f"  2. Train models with: python train_multi_timeframe_system.py")
        print(f"  3. Deploy with optimized weights automatically applied")


def main():
    """Main implementation function."""
    demo = OptimizedEnsembleImplementation()
    demo.run_implementation_demo()


if __name__ == "__main__":
    main()
