#!/usr/bin/env python3
"""
Comprehensive Validation Report Generator
Consolidates all validation metrics into actionable reports.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional, Union
from dataclasses import dataclass
from datetime import datetime
import json
import logging

logger = logging.getLogger(__name__)


@dataclass
class ValidationSummary:
    """Summary of validation results."""
    
    # Core metrics
    mae: float
    rmse: float
    r2: float
    mape: float
    directional_accuracy: float
    
    # Validation status
    data_leakage_passed: bool
    residual_diagnostics_passed: bool
    benchmark_comparison_passed: bool
    model_stability_passed: bool
    
    # Overall assessment
    overall_validation_passed: bool
    deployment_ready: bool
    
    # Issues and warnings
    critical_issues: List[str]
    warnings: List[str]
    recommendations: List[str]


class ValidationReportGenerator:
    """Generate comprehensive validation reports."""
    
    def __init__(self, significance_level: float = 0.05):
        self.significance_level = significance_level
        
    def generate_report(self, 
                       pipeline_results: Dict[str, Any],
                       model_name: str = "Model",
                       timestamp: Optional[str] = None) -> Dict[str, Any]:
        """
        Generate comprehensive validation report.
        
        Parameters:
        -----------
        pipeline_results : dict
            Results from pipeline.run()
        model_name : str
            Name of the model being validated
        timestamp : str, optional
            Timestamp for the report
            
        Returns:
        --------
        dict : Comprehensive validation report
        """
        if timestamp is None:
            timestamp = datetime.now().isoformat()
        
        # Extract components
        metrics = pipeline_results.get('metrics', {})
        leakage_report = pipeline_results.get('leakage_report', {})
        validation_results = pipeline_results.get('validation_results', {})
        split_warnings = pipeline_results.get('split_warnings', [])
        
        # Generate summary
        summary = self._generate_validation_summary(
            metrics, leakage_report, validation_results, split_warnings
        )
        
        # Generate detailed sections
        report = {
            'metadata': {
                'model_name': model_name,
                'timestamp': timestamp,
                'report_version': '1.0.0'
            },
            'summary': summary,
            'detailed_results': self._generate_detailed_results(
                metrics, leakage_report, validation_results, split_warnings
            ),
            'recommendations': self._generate_recommendations(summary),
            'deployment_checklist': self._generate_deployment_checklist(summary)
        }
        
        return report
    
    def _generate_validation_summary(self, 
                                   metrics: Dict[str, Any],
                                   leakage_report: Dict[str, Any],
                                   validation_results: Dict[str, Any],
                                   split_warnings: List[str]) -> ValidationSummary:
        """Generate validation summary."""
        
        # Extract core metrics
        mae = metrics.get('mae', float('inf'))
        rmse = metrics.get('rmse', float('inf'))
        r2 = metrics.get('r2', -float('inf'))
        mape = metrics.get('mape', float('inf'))
        directional_accuracy = metrics.get('directional_accuracy', 0.0)
        
        # Check validation status
        data_leakage_passed = leakage_report.get('passed', False)
        
        residual_diagnostics = validation_results.get('residual_diagnostics', {})
        residual_diagnostics_passed = residual_diagnostics.get('diagnostics_passed', False)
        
        benchmark_comparison = validation_results.get('benchmark_comparison', {})
        benchmark_comparison_passed = len(benchmark_comparison) > 0 and 'error' not in benchmark_comparison
        
        stability_metrics = validation_results.get('stability_metrics', {})
        model_stability_passed = stability_metrics.get('is_stable', False)
        
        # Collect issues and warnings
        critical_issues = []
        warnings = []
        
        # Data leakage issues
        if not data_leakage_passed:
            critical_issues.append("Data leakage detected - model may be overfitted")
        
        # Residual diagnostics issues
        if residual_diagnostics and not residual_diagnostics_passed:
            issues = residual_diagnostics.get('issues', [])
            critical_issues.extend(issues)
            warnings.extend(residual_diagnostics.get('warnings', []))
        
        # Model stability issues
        if stability_metrics:
            if stability_metrics.get('is_overfitted', False):
                critical_issues.append("Model appears to be overfitted")
            if stability_metrics.get('mae_ratio', 1) > 1.5:
                warnings.append("Significant performance degradation on test set")
        
        # Split warnings
        if split_warnings:
            warnings.extend([f"Data split warning: {w}" for w in split_warnings])
        
        # Overall assessment
        overall_validation_passed = (
            data_leakage_passed and 
            residual_diagnostics_passed and 
            model_stability_passed and
            len(critical_issues) == 0
        )
        
        # Deployment readiness
        deployment_ready = (
            overall_validation_passed and
            mae < float('inf') and
            r2 > 0.1 and  # At least some predictive power
            directional_accuracy > 50  # Better than random
        )
        
        # Generate recommendations
        recommendations = self._generate_recommendations_list(
            data_leakage_passed, residual_diagnostics_passed, 
            model_stability_passed, mae, r2, directional_accuracy
        )
        
        return ValidationSummary(
            mae=mae, rmse=rmse, r2=r2, mape=mape, directional_accuracy=directional_accuracy,
            data_leakage_passed=data_leakage_passed,
            residual_diagnostics_passed=residual_diagnostics_passed,
            benchmark_comparison_passed=benchmark_comparison_passed,
            model_stability_passed=model_stability_passed,
            overall_validation_passed=overall_validation_passed,
            deployment_ready=deployment_ready,
            critical_issues=critical_issues,
            warnings=warnings,
            recommendations=recommendations
        )
    
    def _generate_detailed_results(self, 
                                 metrics: Dict[str, Any],
                                 leakage_report: Dict[str, Any],
                                 validation_results: Dict[str, Any],
                                 split_warnings: List[str]) -> Dict[str, Any]:
        """Generate detailed results section."""
        
        return {
            'performance_metrics': {
                'mae': metrics.get('mae', None),
                'rmse': metrics.get('rmse', None),
                'r2': metrics.get('r2', None),
                'mape': metrics.get('mape', None),
                'directional_accuracy': metrics.get('directional_accuracy', None)
            },
            'data_leakage_validation': {
                'passed': leakage_report.get('passed', False),
                'issues': leakage_report.get('issues', []),
                'warnings': leakage_report.get('warnings', [])
            },
            'residual_diagnostics': validation_results.get('residual_diagnostics', {}),
            'benchmark_comparison': validation_results.get('benchmark_comparison', {}),
            'model_stability': validation_results.get('stability_metrics', {}),
            'data_split_warnings': split_warnings
        }
    
    def _generate_recommendations(self, summary: ValidationSummary) -> List[str]:
        """Generate recommendations based on validation results."""
        return summary.recommendations
    
    def _generate_recommendations_list(self, 
                                     data_leakage_passed: bool,
                                     residual_diagnostics_passed: bool,
                                     model_stability_passed: bool,
                                     mae: float, r2: float, directional_accuracy: float) -> List[str]:
        """Generate specific recommendations."""
        recommendations = []
        
        if not data_leakage_passed:
            recommendations.append("CRITICAL: Fix data leakage issues before deployment")
            recommendations.append("Review feature engineering to ensure forward-only processing")
        
        if not residual_diagnostics_passed:
            recommendations.append("Model residuals show issues - consider different model specification")
            recommendations.append("Check for autocorrelation, non-normality, or heteroscedasticity")
        
        if not model_stability_passed:
            recommendations.append("Model shows instability - consider regularization or simpler model")
            recommendations.append("Increase training data or use cross-validation")
        
        if mae > 10:  # High MAE threshold
            recommendations.append("High prediction errors - consider feature engineering or different algorithm")
        
        if r2 < 0.1:  # Low R²
            recommendations.append("Low R² indicates poor model fit - review features and target variable")
        
        if directional_accuracy < 55:  # Barely better than random
            recommendations.append("Low directional accuracy - model may not be suitable for trading")
        
        if data_leakage_passed and residual_diagnostics_passed and model_stability_passed:
            recommendations.append("Model validation passed - ready for production deployment")
            recommendations.append("Consider implementing monitoring for model drift")
        
        return recommendations
    
    def _generate_deployment_checklist(self, summary: ValidationSummary) -> Dict[str, bool]:
        """Generate deployment readiness checklist."""
        return {
            'data_leakage_prevention': summary.data_leakage_passed,
            'residual_diagnostics_passed': summary.residual_diagnostics_passed,
            'model_stability_verified': summary.model_stability_passed,
            'performance_acceptable': summary.mae < float('inf') and summary.r2 > 0.1,
            'directional_accuracy_sufficient': summary.directional_accuracy > 50,
            'no_critical_issues': len(summary.critical_issues) == 0,
            'overall_validation_passed': summary.overall_validation_passed,
            'deployment_ready': summary.deployment_ready
        }
    
    def generate_text_report(self, report: Dict[str, Any]) -> str:
        """Generate human-readable text report."""
        lines = []
        
        # Header
        lines.append("=" * 80)
        lines.append(f"MODEL VALIDATION REPORT - {report['metadata']['model_name']}")
        lines.append("=" * 80)
        lines.append(f"Generated: {report['metadata']['timestamp']}")
        lines.append("")
        
        # Summary
        summary = report['summary']
        lines.append("EXECUTIVE SUMMARY")
        lines.append("-" * 40)
        lines.append(f"Overall Validation: {'PASSED' if summary.overall_validation_passed else 'FAILED'}")
        lines.append(f"Deployment Ready: {'YES' if summary.deployment_ready else 'NO'}")
        lines.append("")
        
        # Performance Metrics
        lines.append("PERFORMANCE METRICS")
        lines.append("-" * 40)
        lines.append(f"MAE: {summary.mae:.4f}")
        lines.append(f"RMSE: {summary.rmse:.4f}")
        lines.append(f"R²: {summary.r2:.4f}")
        lines.append(f"MAPE: {summary.mape:.2f}%")
        lines.append(f"Directional Accuracy: {summary.directional_accuracy:.1f}%")
        lines.append("")
        
        # Validation Status
        lines.append("VALIDATION STATUS")
        lines.append("-" * 40)
        lines.append(f"Data Leakage Prevention: {'PASSED' if summary.data_leakage_passed else 'FAILED'}")
        lines.append(f"Residual Diagnostics: {'PASSED' if summary.residual_diagnostics_passed else 'FAILED'}")
        lines.append(f"Benchmark Comparison: {'PASSED' if summary.benchmark_comparison_passed else 'FAILED'}")
        lines.append(f"Model Stability: {'PASSED' if summary.model_stability_passed else 'FAILED'}")
        lines.append("")
        
        # Issues
        if summary.critical_issues:
            lines.append("CRITICAL ISSUES")
            lines.append("-" * 40)
            for issue in summary.critical_issues:
                lines.append(f"❌ {issue}")
            lines.append("")
        
        if summary.warnings:
            lines.append("WARNINGS")
            lines.append("-" * 40)
            for warning in summary.warnings:
                lines.append(f"⚠️  {warning}")
            lines.append("")
        
        # Recommendations
        lines.append("RECOMMENDATIONS")
        lines.append("-" * 40)
        for rec in summary.recommendations:
            lines.append(f"• {rec}")
        lines.append("")
        
        # Deployment Checklist
        checklist = report['deployment_checklist']
        lines.append("DEPLOYMENT CHECKLIST")
        lines.append("-" * 40)
        for item, status in checklist.items():
            status_icon = "✅" if status else "❌"
            lines.append(f"{status_icon} {item.replace('_', ' ').title()}")
        lines.append("")
        
        lines.append("=" * 80)
        
        return "\n".join(lines)
    
    def save_report(self, report: Dict[str, Any], filepath: str, format: str = 'json') -> None:
        """Save validation report to file."""
        if format.lower() == 'json':
            with open(filepath, 'w') as f:
                json.dump(report, f, indent=2, default=str)
        elif format.lower() == 'txt':
            text_report = self.generate_text_report(report)
            with open(filepath, 'w') as f:
                f.write(text_report)
        else:
            raise ValueError(f"Unsupported format: {format}")


# Example usage
if __name__ == "__main__":
    # Create sample pipeline results
    sample_results = {
        'metrics': {
            'mae': 2.5,
            'rmse': 3.2,
            'r2': 0.75,
            'mape': 1.2,
            'directional_accuracy': 65.0
        },
        'leakage_report': {
            'passed': True,
            'issues': [],
            'warnings': []
        },
        'validation_results': {
            'residual_diagnostics': {
                'diagnostics_passed': True,
                'ljung_box_passed': True,
                'jarque_bera_passed': True,
                'arch_passed': True,
                'issues': [],
                'warnings': []
            },
            'benchmark_comparison': {
                'our_model_rank': 1,
                'improvement_over_best_benchmark': 15.2
            },
            'stability_metrics': {
                'is_stable': True,
                'is_overfitted': False,
                'mae_ratio': 1.1
            }
        },
        'split_warnings': []
    }
    
    # Generate report
    generator = ValidationReportGenerator()
    report = generator.generate_report(sample_results, "Sample Model")
    
    # Print text report
    print(generator.generate_text_report(report))
    
    # Save reports
    generator.save_report(report, "validation_report.json", "json")
    generator.save_report(report, "validation_report.txt", "txt")

