#!/usr/bin/env python3
"""
Master Specialized Training Script
Executes all specialized model training: Shadow Mode, SOFI Directional, DIS ARIMA, High Regime Pooling.
"""

import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Any

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('validation_results/specialized_training/master_training.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class SpecializedTrainingMaster:
    """Master controller for all specialized training tasks."""
    
    def __init__(self):
        """Initialize specialized training master."""
        self.start_time = datetime.now()
        self.results = {}
        
        # Create output directories
        self._create_directories()
        
        logger.info("Specialized Training Master initialized")
        logger.info(f"Start time: {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    
    def _create_directories(self):
        """Create necessary output directories."""
        base_path = Path("validation_results/specialized_training")
        base_path.mkdir(parents=True, exist_ok=True)
        
        (base_path / "logs").mkdir(exist_ok=True)
        (base_path / "reports").mkdir(exist_ok=True)
    
    def run_shadow_mode_deployment(self) -> Dict[str, Any]:
        """Run shadow mode deployment for Tier 1 assets."""
        logger.info(f"\n{'='*70}")
        logger.info("PHASE 1: SHADOW MODE DEPLOYMENT")
        logger.info(f"{'='*70}")
        
        try:
            from deploy_shadow_mode import ShadowModeDeployment
            
            deployment = ShadowModeDeployment()
            results = deployment.deploy_all_tickers()
            
            self.results['shadow_mode'] = results
            logger.info("✓ Shadow mode deployment completed")
            
            return results
            
        except Exception as e:
            logger.error(f"Shadow mode deployment failed: {e}")
            self.results['shadow_mode'] = {'error': str(e)}
            return {'error': str(e)}
    
    def run_sofi_directional_training(self) -> Dict[str, Any]:
        """Run SOFI directional training with 5x penalty."""
        logger.info(f"\n{'='*70}")
        logger.info("PHASE 2: SOFI DIRECTIONAL TRAINING")
        logger.info(f"{'='*70}")
        
        try:
            from xgboost_directional_tuning import DirectionalTuningTrainer
            
            trainer = DirectionalTuningTrainer(
                ticker='SOFI',
                directional_loss_weight=5.0
            )
            
            results = trainer.run_full_training()
            
            self.results['sofi_directional'] = results
            logger.info("✓ SOFI directional training completed")
            
            return results
            
        except Exception as e:
            logger.error(f"SOFI directional training failed: {e}")
            self.results['sofi_directional'] = {'error': str(e)}
            return {'error': str(e)}
    
    def run_dis_arima_adjustment(self) -> Dict[str, Any]:
        """Run DIS ARIMA weight adjustment to 80%."""
        logger.info(f"\n{'='*70}")
        logger.info("PHASE 3: DIS ARIMA WEIGHT ADJUSTMENT")
        logger.info(f"{'='*70}")
        
        try:
            from arima_weight_adjustment import ARIMAWeightAdjustment
            
            adjustment = ARIMAWeightAdjustment(ticker='DIS', arima_weight=0.8)
            results = adjustment.run_full_adjustment()
            
            self.results['dis_arima'] = results
            logger.info("✓ DIS ARIMA adjustment completed")
            
            return results
            
        except Exception as e:
            logger.error(f"DIS ARIMA adjustment failed: {e}")
            self.results['dis_arima'] = {'error': str(e)}
            return {'error': str(e)}
    
    def run_high_regime_pooling(self) -> Dict[str, Any]:
        """Run high regime pooling for unified model."""
        logger.info(f"\n{'='*70}")
        logger.info("PHASE 4: HIGH REGIME POOLING")
        logger.info(f"{'='*70}")
        
        try:
            from high_regime_pooling import HighRegimePooling
            
            pooling = HighRegimePooling(
                tickers=['CLSK', 'CRWD', 'TSM', 'SMR'],
                step_size=3
            )
            
            results = pooling.run_full_pooling()
            
            self.results['high_regime'] = results
            logger.info("✓ High regime pooling completed")
            
            return results
            
        except Exception as e:
            logger.error(f"High regime pooling failed: {e}")
            self.results['high_regime'] = {'error': str(e)}
            return {'error': str(e)}
    
    def generate_master_report(self) -> Dict[str, Any]:
        """Generate comprehensive master report."""
        logger.info(f"\n{'='*70}")
        logger.info("GENERATING MASTER REPORT")
        logger.info(f"{'='*70}")
        
        end_time = datetime.now()
        duration = end_time - self.start_time
        
        # Count successful vs failed phases
        successful_phases = [k for k, v in self.results.items() if 'error' not in v]
        failed_phases = [k for k, v in self.results.items() if 'error' in v]
        
        # Extract key metrics
        metrics_summary = {}
        
        if 'shadow_mode' in self.results and 'error' not in self.results['shadow_mode']:
            shadow_results = self.results['shadow_mode']
            metrics_summary['shadow_mode'] = {
                'successful_tickers': [k for k, v in shadow_results.items() if 'error' not in v],
                'failed_tickers': [k for k, v in shadow_results.items() if 'error' in v]
            }
        
        if 'sofi_directional' in self.results and 'error' not in self.results['sofi_directional']:
            sofi_results = self.results['sofi_directional']
            metrics_summary['sofi_directional'] = {
                'directional_accuracy': sofi_results.get('validation_results', {}).get('mean_directional_accuracy', 'N/A'),
                'mae_pct': sofi_results.get('validation_results', {}).get('mean_mae_pct', 'N/A')
            }
        
        if 'dis_arima' in self.results and 'error' not in self.results['dis_arima']:
            dis_results = self.results['dis_arima']
            metrics_summary['dis_arima'] = {
                'mae_pct': dis_results.get('validation_results', {}).get('mean_mae_pct', 'N/A'),
                'directional_accuracy': dis_results.get('validation_results', {}).get('mean_directional_accuracy', 'N/A'),
                'arima_weight': dis_results.get('validation_results', {}).get('arima_weight', 'N/A')
            }
        
        if 'high_regime' in self.results and 'error' not in self.results['high_regime']:
            high_results = self.results['high_regime']
            metrics_summary['high_regime'] = {
                'n_windows': high_results.get('high_windows', []),
                'directional_accuracy': high_results.get('test_results', {}).get('overall_directional_accuracy', 'N/A'),
                'mae': high_results.get('test_results', {}).get('overall_mae', 'N/A')
            }
        
        # Create master report
        master_report = {
            'execution_summary': {
                'start_time': self.start_time.isoformat(),
                'end_time': end_time.isoformat(),
                'duration_minutes': duration.total_seconds() / 60,
                'successful_phases': successful_phases,
                'failed_phases': failed_phases,
                'total_phases': len(self.results)
            },
            'metrics_summary': metrics_summary,
            'detailed_results': self.results,
            'recommendations': self._generate_recommendations()
        }
        
        # Save master report
        report_path = Path(f"validation_results/specialized_training/reports/master_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        with open(report_path, 'w') as f:
            json.dump(master_report, f, indent=2)
        
        logger.info(f"✓ Master report saved: {report_path}")
        
        return master_report
    
    def _generate_recommendations(self) -> Dict[str, Any]:
        """Generate recommendations based on results."""
        recommendations = {
            'immediate_actions': [],
            'monitoring_requirements': [],
            'next_steps': []
        }
        
        # Analyze results and generate recommendations
        if 'shadow_mode' in self.results and 'error' not in self.results['shadow_mode']:
            recommendations['immediate_actions'].append(
                "Monitor shadow mode deployments for 14 days before production rollout"
            )
        
        if 'sofi_directional' in self.results and 'error' not in self.results['sofi_directional']:
            sofi_dir_acc = self.results['sofi_directional'].get('validation_results', {}).get('mean_directional_accuracy', 0)
            if sofi_dir_acc > 58:
                recommendations['immediate_actions'].append(
                    f"SOFI directional model achieved {sofi_dir_acc:.1f}% accuracy - ready for production"
                )
            else:
                recommendations['next_steps'].append(
                    f"SOFI directional model at {sofi_dir_acc:.1f}% - consider additional tuning"
                )
        
        if 'dis_arima' in self.results and 'error' not in self.results['dis_arima']:
            dis_mae = self.results['dis_arima'].get('validation_results', {}).get('mean_mae_pct', 0)
            if dis_mae < 0.15:
                recommendations['immediate_actions'].append(
                    f"DIS price-level model maintained {dis_mae:.2f}% MAE - excellent for options trading"
                )
        
        if 'high_regime' in self.results and 'error' not in self.results['high_regime']:
            high_dir_acc = self.results['high_regime'].get('test_results', {}).get('overall_directional_accuracy', 0)
            if high_dir_acc > 58:
                recommendations['immediate_actions'].append(
                    f"High regime model achieved {high_dir_acc:.1f}% accuracy - ready for volatile markets"
                )
        
        # General recommendations
        recommendations['monitoring_requirements'].extend([
            "Monitor model performance daily for first week",
            "Set up alerts for significant performance degradation",
            "Track regime-specific performance metrics"
        ])
        
        recommendations['next_steps'].extend([
            "Deploy specialized models to production environment",
            "Implement A/B testing framework for model comparison",
            "Develop automated retraining pipeline"
        ])
        
        return recommendations
    
    def run_all_training(self) -> Dict[str, Any]:
        """Run all specialized training phases."""
        logger.info(f"\n{'='*70}")
        logger.info("SPECIALIZED TRAINING MASTER - STARTING ALL PHASES")
        logger.info(f"{'='*70}")
        
        try:
            # Phase 1: Shadow Mode Deployment
            self.run_shadow_mode_deployment()
            
            # Phase 2: SOFI Directional Training
            self.run_sofi_directional_training()
            
            # Phase 3: DIS ARIMA Adjustment
            self.run_dis_arima_adjustment()
            
            # Phase 4: High Regime Pooling
            self.run_high_regime_pooling()
            
            # Generate master report
            master_report = self.generate_master_report()
            
            # Log final summary
            logger.info(f"\n{'='*70}")
            logger.info("SPECIALIZED TRAINING MASTER - COMPLETED")
            logger.info(f"{'='*70}")
            
            successful = len([k for k, v in self.results.items() if 'error' not in v])
            total = len(self.results)
            
            logger.info(f"Phases completed: {successful}/{total}")
            logger.info(f"Duration: {(datetime.now() - self.start_time).total_seconds() / 60:.1f} minutes")
            
            if successful == total:
                logger.info("🎯 All specialized training phases completed successfully!")
            else:
                logger.warning(f"⚠️  {total - successful} phases failed - check logs for details")
            
            return master_report
            
        except Exception as e:
            logger.error(f"Specialized training master failed: {e}")
            raise

def main():
    """Main execution function."""
    try:
        # Initialize and run all training
        master = SpecializedTrainingMaster()
        results = master.run_all_training()
        
        print(f"\n🎯 Specialized Training Complete!")
        print(f"Check validation_results/specialized_training/ for detailed results")
        
    except Exception as e:
        logger.error(f"Specialized training master failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
