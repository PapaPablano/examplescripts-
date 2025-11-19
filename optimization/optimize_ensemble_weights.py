#!/usr/bin/env python3
"""
Ensemble Weight Optimization Script

Optimizes weights for multi-timeframe ensemble based on performance data.
Uses grid search and performance-based optimization to find optimal weights.
"""

import numpy as np
import pandas as pd
import json
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import logging
from sklearn.metrics import mean_absolute_error, mean_squared_error
from itertools import product
import warnings
warnings.filterwarnings('ignore')

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class EnsembleWeightOptimizer:
    """
    Optimizes ensemble weights based on performance data.
    """
    
    def __init__(self, timeframes: List[int] = [5, 20, 50, 200]):
        self.timeframes = timeframes
        self.performance_data = {}
        self.optimal_weights = {}
        
    def load_performance_data(self, results_file: str = "REAL_STOCK_DATA_RESULTS.md"):
        """Load performance data from results file."""
        try:
            with open(results_file, 'r') as f:
                content = f.read()
            
            # Parse performance data from markdown
            lines = content.split('\n')
            in_performance_section = False
            
            for line in lines:
                if "Per-Timeframe Performance" in line:
                    in_performance_section = True
                    continue
                elif "Baseline Comparison" in line:
                    break
                elif in_performance_section and "|" in line and "TF" in line:
                    parts = [p.strip() for p in line.split('|') if p.strip()]
                    if len(parts) >= 4 and parts[0].startswith('TF'):
                        try:
                            tf = int(parts[0].split()[1])
                            # Remove markdown formatting (**text**)
                            mae_str = parts[1].replace('**', '').strip()
                            rmse_str = parts[2].replace('**', '').strip()
                            accuracy_str = parts[3].replace('%', '').replace('⭐', '').replace('**', '').strip()
                            
                            mae = float(mae_str)
                            rmse = float(rmse_str)
                            accuracy = float(accuracy_str)
                            
                            self.performance_data[tf] = {
                                'mae': mae,
                                'rmse': rmse,
                                'accuracy': accuracy / 100.0  # Convert to decimal
                            }
                        except (ValueError, IndexError) as e:
                            logger.warning(f"Failed to parse line: {line} - {e}")
                            continue
            
            logger.info(f"Loaded performance data for {len(self.performance_data)} timeframes")
            return True
            
        except FileNotFoundError:
            logger.error(f"Results file not found: {results_file}")
            return False
    
    def calculate_performance_score(self, weights: Dict[int, float], 
                                  metric: str = 'combined') -> float:
        """
        Calculate performance score for given weights.
        
        Args:
            weights: Dictionary of timeframe -> weight
            metric: Scoring metric ('accuracy', 'mae', 'rmse', 'combined')
        
        Returns:
            Performance score (higher is better)
        """
        if not self.performance_data:
            return 0.0
        
        score = 0.0
        
        for tf, weight in weights.items():
            if tf not in self.performance_data:
                continue
                
            data = self.performance_data[tf]
            
            if metric == 'accuracy':
                score += weight * data['accuracy']
            elif metric == 'mae':
                # Lower MAE is better, so we use negative MAE
                score += weight * (1.0 - data['mae'])
            elif metric == 'rmse':
                # Lower RMSE is better, so we use negative RMSE
                score += weight * (1.0 - data['rmse'])
            elif metric == 'combined':
                # Combined score: accuracy + (1 - mae) + (1 - rmse)
                combined = data['accuracy'] + (1.0 - data['mae']) + (1.0 - data['rmse'])
                score += weight * combined
        
        return score
    
    def grid_search_optimization(self, 
                                metric: str = 'combined',
                                resolution: int = 10) -> Dict[int, float]:
        """
        Perform grid search optimization.
        
        Args:
            metric: Optimization metric
            resolution: Grid resolution (higher = more precise)
        
        Returns:
            Optimal weights
        """
        logger.info(f"Starting grid search optimization with {resolution} resolution...")
        
        # Create weight combinations
        weight_values = np.linspace(0.0, 1.0, resolution)
        best_score = -np.inf
        best_weights = {}
        
        total_combinations = resolution ** len(self.timeframes)
        logger.info(f"Testing {total_combinations} weight combinations...")
        
        for i, weight_combo in enumerate(product(weight_values, repeat=len(self.timeframes))):
            # Normalize weights to sum to 1
            weights = {tf: w for tf, w in zip(self.timeframes, weight_combo)}
            total_weight = sum(weights.values())
            
            if total_weight == 0:
                continue
                
            # Normalize
            weights = {tf: w/total_weight for tf, w in weights.items()}
            
            score = self.calculate_performance_score(weights, metric)
            
            if score > best_score:
                best_score = score
                best_weights = weights.copy()
            
            if (i + 1) % 1000 == 0:
                logger.info(f"Processed {i+1}/{total_combinations} combinations...")
        
        logger.info(f"Grid search complete. Best score: {best_score:.4f}")
        return best_weights
    
    def performance_based_optimization(self) -> Dict[int, float]:
        """
        Optimize weights based on individual timeframe performance.
        
        Returns:
            Performance-based weights
        """
        logger.info("Calculating performance-based weights...")
        
        if not self.performance_data:
            return {tf: 1.0/len(self.timeframes) for tf in self.timeframes}
        
        # Calculate performance scores for each timeframe
        scores = {}
        for tf in self.timeframes:
            if tf in self.performance_data:
                data = self.performance_data[tf]
                # Combined performance score
                score = data['accuracy'] + (1.0 - data['mae']) + (1.0 - data['rmse'])
                scores[tf] = max(score, 0.01)  # Ensure positive weights
            else:
                scores[tf] = 0.01
        
        # Normalize to sum to 1
        total_score = sum(scores.values())
        weights = {tf: score/total_score for tf, score in scores.items()}
        
        logger.info("Performance-based weights calculated")
        return weights
    
    def dominance_analysis(self) -> Dict:
        """
        Analyze timeframe dominance patterns.
        
        Returns:
            Analysis results
        """
        if not self.performance_data:
            return {}
        
        analysis = {
            'best_timeframe': None,
            'performance_ranking': [],
            'dominance_factors': {}
        }
        
        # Find best performing timeframe
        best_tf = None
        best_score = -np.inf
        
        for tf, data in self.performance_data.items():
            score = data['accuracy'] + (1.0 - data['mae']) + (1.0 - data['rmse'])
            if score > best_score:
                best_score = score
                best_tf = tf
        
        analysis['best_timeframe'] = best_tf
        
        # Rank all timeframes
        tf_scores = []
        for tf, data in self.performance_data.items():
            score = data['accuracy'] + (1.0 - data['mae']) + (1.0 - data['rmse'])
            tf_scores.append((tf, score, data))
        
        tf_scores.sort(key=lambda x: x[1], reverse=True)
        analysis['performance_ranking'] = [(tf, score) for tf, score, _ in tf_scores]
        
        # Calculate dominance factors
        if len(tf_scores) > 1:
            best_score = tf_scores[0][1]
            for tf, score, data in tf_scores:
                dominance = score / best_score if best_score > 0 else 0
                analysis['dominance_factors'][tf] = {
                    'score': score,
                    'dominance_ratio': dominance,
                    'accuracy': data['accuracy'],
                    'mae': data['mae'],
                    'rmse': data['rmse']
                }
        
        return analysis
    
    def optimize_weights(self, 
                        method: str = 'performance',
                        metric: str = 'combined') -> Dict[int, float]:
        """
        Main optimization method.
        
        Args:
            method: Optimization method ('performance', 'grid_search', 'hybrid')
            metric: Performance metric for optimization
        
        Returns:
            Optimal weights
        """
        logger.info(f"Starting weight optimization using {method} method...")
        
        if method == 'performance':
            weights = self.performance_based_optimization()
        elif method == 'grid_search':
            weights = self.grid_search_optimization(metric)
        elif method == 'hybrid':
            # Combine performance-based and grid search
            perf_weights = self.performance_based_optimization()
            grid_weights = self.grid_search_optimization(metric)
            
            # Weighted average (70% performance, 30% grid search)
            weights = {}
            for tf in self.timeframes:
                weights[tf] = 0.7 * perf_weights.get(tf, 0.25) + 0.3 * grid_weights.get(tf, 0.25)
            
            # Renormalize
            total = sum(weights.values())
            weights = {tf: w/total for tf, w in weights.items()}
        else:
            raise ValueError(f"Unknown optimization method: {method}")
        
        self.optimal_weights = weights
        logger.info("Weight optimization complete")
        return weights
    
    def save_optimal_weights(self, output_file: str = "optimal_ensemble_weights.json"):
        """Save optimal weights to file."""
        if not self.optimal_weights:
            logger.warning("No optimal weights to save")
            return
        
        output_data = {
            'optimal_weights': self.optimal_weights,
            'timeframes': self.timeframes,
            'performance_data': self.performance_data,
            'optimization_timestamp': pd.Timestamp.now().isoformat()
        }
        
        with open(output_file, 'w') as f:
            json.dump(output_data, f, indent=2)
        
        logger.info(f"Optimal weights saved to {output_file}")
    
    def print_optimization_results(self):
        """Print optimization results."""
        if not self.optimal_weights:
            print("No optimization results available")
            return
        
        print("\n" + "="*60)
        print("ENSEMBLE WEIGHT OPTIMIZATION RESULTS")
        print("="*60)
        
        print(f"\nOptimal Weights:")
        for tf, weight in sorted(self.optimal_weights.items()):
            print(f"  TF {tf:3d}: {weight:.4f} ({weight*100:.1f}%)")
        
        if self.performance_data:
            print(f"\nPerformance Data:")
            for tf, data in sorted(self.performance_data.items()):
                print(f"  TF {tf:3d}: Accuracy={data['accuracy']:.3f}, "
                      f"MAE={data['mae']:.4f}, RMSE={data['rmse']:.4f}")
        
        # Dominance analysis
        analysis = self.dominance_analysis()
        if analysis.get('best_timeframe'):
            print(f"\nBest Performing Timeframe: TF {analysis['best_timeframe']}")
            
            print(f"\nPerformance Ranking:")
            for i, (tf, score) in enumerate(analysis['performance_ranking'], 1):
                print(f"  {i}. TF {tf:3d}: {score:.4f}")
        
        print("\n" + "="*60)


def main():
    """Main optimization function."""
    print("Ensemble Weight Optimization")
    print("="*40)
    
    # Initialize optimizer
    optimizer = EnsembleWeightOptimizer(timeframes=[5, 20, 50, 200])
    
    # Load performance data
    if not optimizer.load_performance_data():
        print("Failed to load performance data. Using default weights.")
        return
    
    # Run optimization
    print("\nRunning optimization...")
    optimal_weights = optimizer.optimize_weights(method='hybrid', metric='combined')
    
    # Save results
    optimizer.save_optimal_weights()
    
    # Print results
    optimizer.print_optimization_results()
    
    print(f"\nOptimization complete! Weights saved to optimal_ensemble_weights.json")


if __name__ == "__main__":
    main()
