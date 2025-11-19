"""
Production Monitoring System for Hybrid Ensemble

Continuous monitoring of:
1. XGBoost model performance (MAE, RMSE, MAPE degradation)
2. ARIMA-GARCH baseline stability
3. Ensemble directional accuracy improvement
4. Model drift detection (via statistical tests)
5. Feature distribution changes
6. Prediction latency and system health
"""

from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import json
import pandas as pd
import numpy as np
from dataclasses import dataclass, asdict
from collections import deque


@dataclass
class PerformanceMetrics:
    """Real-time performance metrics"""
    timestamp: str
    mae: float
    rmse: float
    mape: float
    directional_accuracy: float
    arima_mae: float
    ensemble_improvement: float
    prediction_latency_ms: float
    model_drift_detected: bool
    feature_dist_shift: Optional[str] = None


@dataclass
class ModelHealth:
    """Model health status"""
    is_healthy: bool
    alerts: List[str]
    warnings: List[str]
    last_check: str
    performance_trend: str  # "improving", "stable", "degrading"
    days_until_retraining: int


class ProductionMonitoringSystem:
    """
    Continuous monitoring for deployed hybrid ensemble system.
    
    Tracks:
    - Component performance (ARIMA, XGBoost, Ensemble)
    - Model drift and data shift
    - System health and alerts
    - Retraining recommendations
    """
    
    def __init__(
        self,
        monitoring_dir: Path = Path("monitoring_reports"),
        history_window_days: int = 30,
        alert_config_path: Optional[Path] = None,
    ):
        self.monitoring_dir = monitoring_dir
        self.monitoring_dir.mkdir(exist_ok=True)
        
        self.metrics_file = self.monitoring_dir / "metrics_history.csv"
        self.alerts_file = self.monitoring_dir / "alerts_log.json"
        self.health_file = self.monitoring_dir / "model_health.json"
        
        self.history_window = timedelta(days=history_window_days)
        self.metrics_history: deque = deque(maxlen=1000)  # In-memory history
        self.load_metrics_history()
        
        # Load or create alert thresholds
        self.alert_thresholds = self._load_alert_config(alert_config_path)
        
        # Alert tracking
        self.active_alerts: List[Dict] = []
        self.load_alerts_log()
    
    def _load_alert_config(self, config_path: Optional[Path]) -> Dict:
        """Load alert configuration"""
        if config_path and config_path.exists():
            return json.loads(config_path.read_text(encoding="utf-8"))
        
        # Default thresholds
        return {
            'mae_degradation_pct': 15.0,  # Alert if MAE increases 15%
            'rmse_degradation_pct': 15.0,  # Alert if RMSE increases 15%
            'directional_accuracy_min': 0.50,  # Alert if below 50%
            'ensemble_improvement_min': 0.05,  # Alert if improvement < 5%
            'model_drift_ks_pvalue': 0.05,  # KS test p-value for drift
            'prediction_latency_ms_max': 100,  # Max prediction time
            'retraining_interval_days': 30,  # Retrain if older than 30 days
        }
    
    def load_metrics_history(self) -> None:
        """Load historical metrics from file"""
        if self.metrics_file.exists():
            try:
                df = pd.read_csv(self.metrics_file)
                for _, row in df.iterrows():
                    metrics = PerformanceMetrics(
                        timestamp=row['timestamp'],
                        mae=float(row['mae']),
                        rmse=float(row['rmse']),
                        mape=float(row['mape']),
                        directional_accuracy=float(row['directional_accuracy']),
                        arima_mae=float(row.get('arima_mae', np.nan)),
                        ensemble_improvement=float(row.get('ensemble_improvement', 0)),
                        prediction_latency_ms=float(row.get('prediction_latency_ms', 0)),
                        model_drift_detected=row.get('model_drift_detected', False) == True,
                        feature_dist_shift=row.get('feature_dist_shift'),
                    )
                    self.metrics_history.append(metrics)
            except Exception as e:
                print(f"⚠️  Could not load metrics history: {e}")
    
    def load_alerts_log(self) -> None:
        """Load alert log from file"""
        if self.alerts_file.exists():
            try:
                data = json.loads(self.alerts_file.read_text(encoding="utf-8"))
                self.active_alerts = data.get('active_alerts', [])
            except Exception as e:
                print(f"⚠️  Could not load alerts log: {e}")
    
    def record_metrics(
        self,
        mae: float,
        rmse: float,
        mape: float,
        directional_accuracy: float,
        arima_mae: Optional[float] = None,
        prediction_latency_ms: float = 0,
        model_drift_detected: bool = False,
        feature_dist_shift: Optional[str] = None,
    ) -> PerformanceMetrics:
        """
        Record performance metrics.
        
        Args:
            mae: Mean Absolute Error
            rmse: Root Mean Squared Error
            mape: Mean Absolute Percentage Error
            directional_accuracy: % of correct directional predictions
            arima_mae: ARIMA baseline MAE
            prediction_latency_ms: Prediction time in milliseconds
            model_drift_detected: Whether drift was detected
            feature_dist_shift: Description of feature distribution shift
        
        Returns:
            PerformanceMetrics object
        """
        ensemble_improvement = 0.0
        if arima_mae and arima_mae > 0:
            ensemble_improvement = (arima_mae - mae) / arima_mae
        
        metrics = PerformanceMetrics(
            timestamp=datetime.now().isoformat(),
            mae=mae,
            rmse=rmse,
            mape=mape,
            directional_accuracy=directional_accuracy,
            arima_mae=arima_mae or np.nan,
            ensemble_improvement=ensemble_improvement,
            prediction_latency_ms=prediction_latency_ms,
            model_drift_detected=model_drift_detected,
            feature_dist_shift=feature_dist_shift,
        )
        
        self.metrics_history.append(metrics)
        self._check_alerts(metrics)
        self._save_metrics_history()
        
        return metrics
    
    def _check_alerts(self, metrics: PerformanceMetrics) -> None:
        """Check for alert conditions"""
        alerts = []
        warnings = []
        
        # Check MAE degradation
        if len(self.metrics_history) > 1:
            prev_metrics = list(self.metrics_history)[-2]
            mae_change = (metrics.mae - prev_metrics.mae) / prev_metrics.mae
            
            if mae_change > self.alert_thresholds['mae_degradation_pct'] / 100:
                alerts.append(f"MAE degradation: {mae_change:.1%}")
        
        # Check RMSE degradation
        if len(self.metrics_history) > 1:
            prev_metrics = list(self.metrics_history)[-2]
            rmse_change = (metrics.rmse - prev_metrics.rmse) / prev_metrics.rmse
            
            if rmse_change > self.alert_thresholds['rmse_degradation_pct'] / 100:
                alerts.append(f"RMSE degradation: {rmse_change:.1%}")
        
        # Check directional accuracy
        if metrics.directional_accuracy < self.alert_thresholds['directional_accuracy_min']:
            alerts.append(
                f"Low directional accuracy: {metrics.directional_accuracy:.1%} "
                f"(threshold: {self.alert_thresholds['directional_accuracy_min']:.1%})"
            )
        
        # Check ensemble improvement
        if not np.isnan(metrics.ensemble_improvement):
            if metrics.ensemble_improvement < self.alert_thresholds['ensemble_improvement_min']:
                warnings.append(
                    f"Low ensemble improvement: {metrics.ensemble_improvement:.1%} "
                    f"(target: {self.alert_thresholds['ensemble_improvement_min']:.1%})"
                )
        
        # Check model drift
        if metrics.model_drift_detected:
            alerts.append("Model drift detected")
        
        # Check feature distribution shift
        if metrics.feature_dist_shift:
            warnings.append(f"Feature shift detected: {metrics.feature_dist_shift}")
        
        # Check prediction latency
        if metrics.prediction_latency_ms > self.alert_thresholds['prediction_latency_ms_max']:
            warnings.append(
                f"High prediction latency: {metrics.prediction_latency_ms:.1f}ms "
                f"(threshold: {self.alert_thresholds['prediction_latency_ms_max']}ms)"
            )
        
        # Log alerts
        if alerts:
            alert_record = {
                'timestamp': metrics.timestamp,
                'severity': 'ALERT',
                'messages': alerts,
            }
            self.active_alerts.append(alert_record)
        
        if warnings:
            warning_record = {
                'timestamp': metrics.timestamp,
                'severity': 'WARNING',
                'messages': warnings,
            }
            self.active_alerts.append(warning_record)
    
    def _save_metrics_history(self) -> None:
        """Save metrics history to file"""
        try:
            data = []
            for metrics in self.metrics_history:
                data.append(asdict(metrics))
            
            df = pd.DataFrame(data)
            df.to_csv(self.metrics_file, index=False)
        except Exception as e:
            print(f"⚠️  Failed to save metrics history: {e}")
    
    def get_model_health(self) -> ModelHealth:
        """
        Assess overall model health.
        
        Returns:
            ModelHealth object
        """
        if not self.metrics_history:
            return ModelHealth(
                is_healthy=True,
                alerts=[],
                warnings=["No metrics recorded yet"],
                last_check=datetime.now().isoformat(),
                performance_trend="unknown",
                days_until_retraining=self.alert_thresholds['retraining_interval_days'],
            )
        
        recent_metrics = list(self.metrics_history)[-20:]  # Last 20 observations
        
        # Check for alerts in recent metrics
        recent_alerts = self.active_alerts[-10:]  # Last 10 alerts
        alert_messages = []
        warning_messages = []
        
        for alert in recent_alerts:
            if alert['severity'] == 'ALERT':
                alert_messages.extend(alert['messages'])
            else:
                warning_messages.extend(alert['messages'])
        
        # Determine performance trend
        if len(recent_metrics) >= 5:
            mae_values = [m.mae for m in recent_metrics[-5:]]
            if mae_values[-1] > mae_values[0]:
                trend = "degrading"
            elif mae_values[-1] < mae_values[0]:
                trend = "improving"
            else:
                trend = "stable"
        else:
            trend = "insufficient_data"
        
        # Calculate days since last model update (mock - would come from deployment config)
        days_since_update = 0  # Would track from deployment date
        days_until_retraining = max(0, self.alert_thresholds['retraining_interval_days'] - days_since_update)
        
        is_healthy = len(alert_messages) == 0 and trend != "degrading"
        
        return ModelHealth(
            is_healthy=is_healthy,
            alerts=alert_messages,
            warnings=warning_messages,
            last_check=datetime.now().isoformat(),
            performance_trend=trend,
            days_until_retraining=int(days_until_retraining),
        )
    
    def generate_monitoring_report(self) -> str:
        """
        Generate comprehensive monitoring report.
        
        Returns:
            Formatted monitoring report
        """
        health = self.get_model_health()
        
        report = f"""
╔════════════════════════════════════════════════════════════════════╗
║      HYBRID ENSEMBLE - PRODUCTION MONITORING REPORT                ║
║      Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S'):39} ║
╚════════════════════════════════════════════════════════════════════╝

MODEL HEALTH STATUS
───────────────────────────────────────────────────────────────────
Overall Status: {'✅ HEALTHY' if health.is_healthy else '⚠️  DEGRADED'}
Performance Trend: {health.performance_trend.upper()}
Days Until Retraining: {health.days_until_retraining}

"""
        
        if health.alerts:
            report += f"ACTIVE ALERTS ({len(health.alerts)}):\n"
            for alert in health.alerts:
                report += f"  ✗ {alert}\n"
            report += "\n"
        else:
            report += "ACTIVE ALERTS: None\n\n"
        
        if health.warnings:
            report += f"WARNINGS ({len(health.warnings)}):\n"
            for warning in health.warnings:
                report += f"  ⚠️  {warning}\n"
            report += "\n"
        else:
            report += "WARNINGS: None\n\n"
        
        # Performance metrics summary
        if self.metrics_history:
            recent = list(self.metrics_history)[-1]
            older = list(self.metrics_history)[0] if len(self.metrics_history) > 1 else recent
            
            report += f"""RECENT PERFORMANCE METRICS
───────────────────────────────────────────────────────────────────
MAE (Mean Absolute Error):     {recent.mae:8.4f}
RMSE (Root Mean Squared Error): {recent.rmse:8.4f}
MAPE (Mean Absolute % Error):  {recent.mape:8.2f}%
Directional Accuracy:          {recent.directional_accuracy:8.1%}

Ensemble vs ARIMA Baseline:
  ARIMA MAE:                    {recent.arima_mae:8.4f}
  Ensemble Improvement:         {recent.ensemble_improvement:8.1%}

System Performance:
  Prediction Latency:           {recent.prediction_latency_ms:8.1f}ms
  Model Drift Detected:         {'Yes' if recent.model_drift_detected else 'No'}

PERFORMANCE TREND (Last 5 observations)
───────────────────────────────────────────────────────────────────
"""
            
            if len(self.metrics_history) >= 5:
                recent_5 = list(self.metrics_history)[-5:]
                mae_trend = [f"{m.mae:.2f}" for m in recent_5]
                acc_trend = [f"{m.directional_accuracy:.1%}" for m in recent_5]
                
                report += f"MAE:                {' → '.join(mae_trend)}\n"
                report += f"Accuracy:           {' → '.join(acc_trend)}\n"
        
        report += f"""
═══════════════════════════════════════════════════════════════════

RECOMMENDATIONS
───────────────────────────────────────────────────────────────────
"""
        
        if not health.is_healthy:
            report += "⚠️  MODEL RETRAINING RECOMMENDED\n"
            report += "   Action: Run xgboost_tuning.py with fresh data\n"
        
        if health.days_until_retraining <= 7:
            report += f"⚠️  PROACTIVE RETRAINING ADVISED\n"
            report += f"   Days until recommended retraining: {health.days_until_retraining}\n"
        
        if health.performance_trend == "improving":
            report += "✓ Performance is improving - continue monitoring\n"
        elif health.performance_trend == "degrading":
            report += "✗ Performance is degrading - investigate immediately\n"
        
        report += f"""
═══════════════════════════════════════════════════════════════════

For detailed analysis, see:
  • Metrics: {self.metrics_file}
  • Alerts: {self.alerts_file}
  • Health: {self.health_file}

═══════════════════════════════════════════════════════════════════
"""
        return report
    
    def save_monitoring_report(self) -> Path:
        """Save monitoring report to file"""
        report = self.generate_monitoring_report()
        report_path = self.monitoring_dir / f"monitoring_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        report_path.write_text(report, encoding="utf-8")
        return report_path
    
    def export_metrics_for_dashboard(self) -> Dict:
        """
        Export metrics in format suitable for dashboards/APIs.
        
        Returns:
            Dictionary with metrics for external consumption
        """
        if not self.metrics_history:
            return {}
        
        recent = list(self.metrics_history)[-1]
        health = self.get_model_health()
        
        return {
            'timestamp': recent.timestamp,
            'metrics': {
                'mae': recent.mae,
                'rmse': recent.rmse,
                'mape': recent.mape,
                'directional_accuracy': recent.directional_accuracy,
                'ensemble_improvement': recent.ensemble_improvement,
            },
            'health': {
                'status': 'HEALTHY' if health.is_healthy else 'DEGRADED',
                'trend': health.performance_trend,
                'alerts_count': len(health.alerts),
                'warnings_count': len(health.warnings),
            },
            'system': {
                'prediction_latency_ms': recent.prediction_latency_ms,
                'model_drift_detected': recent.model_drift_detected,
            },
        }


if __name__ == "__main__":
    # Example usage
    monitor = ProductionMonitoringSystem()
    
    # Simulate some metrics
    for i in range(5):
        monitor.record_metrics(
            mae=15.0 + i * 0.1,
            rmse=19.0 + i * 0.1,
            mape=2.5 + i * 0.01,
            directional_accuracy=0.58 - i * 0.01,
            arima_mae=17.5,
            prediction_latency_ms=50 + i * 5,
            model_drift_detected=False,
        )
    
    # Generate and display report
    print(monitor.generate_monitoring_report())
    report_path = monitor.save_monitoring_report()
    print(f"\n✓ Report saved to: {report_path}")
