#!/usr/bin/env python3
"""
Shadow Mode Deployment Script
Deploys specialized models for Tier 1 assets in shadow mode for 14 days.
"""

import json
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List
import pandas as pd
import numpy as np

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from main_production_system.core.walk_forward_validation import WalkForwardValidator
from main_production_system.core.hybrid_ensemble import HybridEnsemble

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('validation_results/shadow_mode/shadow_deployment.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class ShadowModeDeployment:
    """Manages shadow mode deployment for specialized models."""
    
    def __init__(self, config_path: str = "main_production_system/config/shadow_mode_config.json"):
        """Initialize shadow mode deployment."""
        self.config = self._load_config(config_path)
        self.shadow_config = self.config['shadow_mode']
        self.start_date = datetime.now()
        self.end_date = self.start_date + timedelta(days=self.shadow_config['duration_days'])
        
        # Create output directories
        self._create_directories()
        
        logger.info(f"Shadow mode deployment initialized for {self.shadow_config['duration_days']} days")
        logger.info(f"Tickers: {self.shadow_config['tickers']}")
        logger.info(f"Start: {self.start_date.strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info(f"End: {self.end_date.strftime('%Y-%m-%d %H:%M:%S')}")
    
    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """Load shadow mode configuration."""
        try:
            with open(config_path, 'r') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load config from {config_path}: {e}")
            raise
    
    def _create_directories(self):
        """Create necessary output directories."""
        base_path = Path("validation_results/shadow_mode")
        base_path.mkdir(parents=True, exist_ok=True)
        
        (base_path / "predictions").mkdir(exist_ok=True)
        (base_path / "performance").mkdir(exist_ok=True)
        (base_path / "models").mkdir(exist_ok=True)
        (base_path / "logs").mkdir(exist_ok=True)
    
    def load_ticker_data(self, ticker: str) -> pd.DataFrame:
        """Load data for a specific ticker."""
        # Try walk-forward-csv folder first
        walk_forward_dir = Path('/Users/ericpeterson/ml_analysis_platform/walk-foward-csv')
        
        # Try multiple naming patterns
        data_paths = [
            walk_forward_dir / f'NASDAQ_{ticker}_2019_2021.csv',
            walk_forward_dir / f'NASDAQ_{ticker}, 120_*.csv',
            walk_forward_dir / f'NYSE_{ticker}, 120_*.csv',
            walk_forward_dir / f'NASDAQ_{ticker}, 240_*.csv',
        ]
        
        # Also check for files using glob patterns
        for pattern in [f'*{ticker}*.csv']:
            matching_files = list(walk_forward_dir.glob(pattern))
            if matching_files:
                data_paths.insert(0, matching_files[0])
        
        for data_path in data_paths:
            if data_path.exists():
                logger.info(f"Loading {ticker} data from: {data_path}")
                df = pd.read_csv(data_path)
                
                # Handle timestamp column
                if 'timestamp' in df.columns and df['timestamp'].dtype == 'object':
                    df['timestamp'] = pd.to_datetime(df['timestamp'])
                elif 'time' in df.columns:
                    df['timestamp'] = pd.to_datetime(df['time'], unit='s', utc=True)
                elif 'date' in df.columns:
                    df['timestamp'] = pd.to_datetime(df['date'], utc=True)
                
                # Ensure we have OHLC data
                required_cols = ['open', 'high', 'low', 'close']
                if all(col in df.columns for col in required_cols):
                    df = df.sort_values('timestamp').reset_index(drop=True)
                    logger.info(f"✓ Loaded {len(df)} data points for {ticker}")
                    return df
                else:
                    logger.warning(f"Missing required columns in {data_path}")
                    continue
        
        raise FileNotFoundError(f"No data found for ticker {ticker}")
    
    def create_specialized_model(self, ticker: str, model_type: str) -> HybridEnsemble:
        """Create a specialized model based on ticker and model type."""
        model_config = self.shadow_config['model_configs'][model_type]
        
        logger.info(f"Creating {model_type} model for {ticker}")
        logger.info(f"ARIMA weight: {model_config['arima_weight']}")
        logger.info(f"XGBoost weight: {model_config['xgb_weight']}")
        logger.info(f"Directional loss weight: {model_config['directional_loss_weight']}")
        
        # Create config for hybrid ensemble with specialized weights
        ensemble_config = {
            'ensemble_weights': {
                'xgboost': model_config['xgb_weight'],
                'arima_garch': model_config['arima_weight']
            },
            'confidence_threshold': 0.7,
            'directional_threshold': 0.02,
            'max_prediction_horizon': 5
        }
        
        # Create hybrid ensemble with specialized config
        ensemble = HybridEnsemble(config=ensemble_config)
        
        return ensemble
    
    def run_shadow_validation(self, ticker: str) -> Dict[str, Any]:
        """Run shadow mode validation for a specific ticker."""
        logger.info(f"\n{'='*70}")
        logger.info(f"SHADOW MODE VALIDATION: {ticker}")
        logger.info(f"{'='*70}")
        
        try:
            # Load data
            data = self.load_ticker_data(ticker)
            
            # Get model type and create specialized model
            model_type = self.shadow_config['expected_metrics'][ticker]['model_type']
            ensemble = self.create_specialized_model(ticker, model_type)
            
            # Initialize validator with shadow mode params
            validator = WalkForwardValidator(
                initial_train_size=self.shadow_config['validation_params']['initial_train_size'],
                test_size=self.shadow_config['validation_params']['test_size'],
                step_size=self.shadow_config['validation_params']['step_size'],
                window_type=self.shadow_config['validation_params']['window_type']
            )
            
            # Run validation
            summary = validator.validate_ensemble(
                data=data,
                ticker=ticker,
                ensemble=ensemble,
                save_results=True
            )
            
            # Calculate performance metrics
            performance = {
                'ticker': ticker,
                'model_type': model_type,
                'timestamp': datetime.now().isoformat(),
                'total_windows': summary.total_windows,
                'mean_mae': summary.mean_mae,
                'mean_mae_pct': summary.mae_as_pct_of_price,
                'mean_directional_accuracy': summary.mean_directional_accuracy,
                'stable_windows': summary.stable_windows,
                'volatile_windows': summary.volatile_windows,
                'best_window_mae': summary.best_window['mae'],
                'worst_window_mae': summary.worst_window['mae'],
                'expected_mae_pct': self.shadow_config['expected_metrics'][ticker]['mae_pct'],
                'expected_direction': self.shadow_config['expected_metrics'][ticker]['direction'],
                'mae_improvement': summary.mae_as_pct_of_price - self.shadow_config['expected_metrics'][ticker]['mae_pct'],
                'direction_improvement': summary.mean_directional_accuracy - self.shadow_config['expected_metrics'][ticker]['direction']
            }
            
            # Save performance log
            self._save_performance_log(ticker, performance)
            
            # Log results
            logger.info(f"\nSHADOW MODE RESULTS: {ticker}")
            logger.info(f"Model Type: {model_type}")
            logger.info(f"MAE: {summary.mean_mae:.2f} ({summary.mae_as_pct_of_price:.2f}%)")
            logger.info(f"Directional Accuracy: {summary.mean_directional_accuracy:.1f}%")
            logger.info(f"Expected MAE: {self.shadow_config['expected_metrics'][ticker]['mae_pct']:.2f}%")
            logger.info(f"Expected Direction: {self.shadow_config['expected_metrics'][ticker]['direction']:.1f}%")
            logger.info(f"MAE Improvement: {performance['mae_improvement']:+.2f}%")
            logger.info(f"Direction Improvement: {performance['direction_improvement']:+.1f}%")
            
            return performance
            
        except Exception as e:
            logger.error(f"Shadow validation failed for {ticker}: {e}")
            return {
                'ticker': ticker,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }
    
    def _save_performance_log(self, ticker: str, performance: Dict[str, Any]):
        """Save performance log for a ticker."""
        log_path = Path("validation_results/shadow_mode/performance") / f"{ticker}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        with open(log_path, 'w') as f:
            json.dump(performance, f, indent=2)
        
        logger.info(f"✓ Saved performance log: {log_path}")
    
    def deploy_all_tickers(self) -> Dict[str, Any]:
        """Deploy shadow mode for all configured tickers."""
        logger.info(f"\n{'='*70}")
        logger.info("SHADOW MODE DEPLOYMENT STARTING")
        logger.info(f"{'='*70}")
        
        results = {}
        
        for ticker in self.shadow_config['tickers']:
            try:
                results[ticker] = self.run_shadow_validation(ticker)
            except Exception as e:
                logger.error(f"Failed to deploy {ticker}: {e}")
                results[ticker] = {'error': str(e)}
        
        # Generate summary report
        self._generate_summary_report(results)
        
        return results
    
    def _generate_summary_report(self, results: Dict[str, Any]):
        """Generate summary report of shadow mode deployment."""
        logger.info(f"\n{'='*70}")
        logger.info("SHADOW MODE DEPLOYMENT SUMMARY")
        logger.info(f"{'='*70}")
        
        successful_deployments = [k for k, v in results.items() if 'error' not in v]
        failed_deployments = [k for k, v in results.items() if 'error' in v]
        
        logger.info(f"Successful deployments: {len(successful_deployments)}")
        logger.info(f"Failed deployments: {len(failed_deployments)}")
        
        if successful_deployments:
            logger.info("\nPerformance Summary:")
            for ticker in successful_deployments:
                perf = results[ticker]
                logger.info(f"  {ticker}: MAE {perf['mean_mae_pct']:.2f}%, Dir {perf['mean_directional_accuracy']:.1f}%")
        
        if failed_deployments:
            logger.info("\nFailed Deployments:")
            for ticker in failed_deployments:
                logger.info(f"  {ticker}: {results[ticker]['error']}")
        
        # Save summary to file
        summary_path = Path("validation_results/shadow_mode/summary_report.json")
        with open(summary_path, 'w') as f:
            json.dump({
                'deployment_start': self.start_date.isoformat(),
                'deployment_end': self.end_date.isoformat(),
                'successful_deployments': successful_deployments,
                'failed_deployments': failed_deployments,
                'results': results
            }, f, indent=2)
        
        logger.info(f"\n✓ Summary report saved: {summary_path}")

def main():
    """Main execution function."""
    try:
        # Initialize shadow mode deployment
        deployment = ShadowModeDeployment()
        
        # Deploy all tickers
        results = deployment.deploy_all_tickers()
        
        logger.info("\n🎯 Shadow mode deployment completed!")
        logger.info("Monitor logs in validation_results/shadow_mode/ for ongoing performance")
        
    except Exception as e:
        logger.error(f"Shadow mode deployment failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
