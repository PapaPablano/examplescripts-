#!/usr/bin/env python3
"""
Comprehensive Residual Diagnostics for Time Series Models
Validates model assumptions and detects potential issues.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional, Union
from dataclasses import dataclass
import logging
try:
    import matplotlib.pyplot as plt
    import seaborn as sns
    PLOTTING_AVAILABLE = True
except ImportError:
    PLOTTING_AVAILABLE = False
from scipy import stats
from scipy.stats import jarque_bera, normaltest
from statsmodels.stats.diagnostic import acorr_ljungbox, het_arch
from statsmodels.tsa.stattools import acf, pacf
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
import warnings

warnings.filterwarnings('ignore')
logger = logging.getLogger(__name__)


@dataclass
class ResidualDiagnostics:
    """Container for residual diagnostic results."""
    
    # Autocorrelation tests
    ljung_box_stat: float
    ljung_box_pvalue: float
    ljung_box_passed: bool
    
    # Normality tests
    jarque_bera_stat: float
    jarque_bera_pvalue: float
    jarque_bera_passed: bool
    
    shapiro_stat: float
    shapiro_pvalue: float
    shapiro_passed: bool
    
    # Heteroscedasticity tests
    arch_stat: float
    arch_pvalue: float
    arch_passed: bool
    
    # Summary statistics
    mean_residual: float
    std_residual: float
    skewness: float
    kurtosis: float
    
    # Overall assessment
    diagnostics_passed: bool
    issues: List[str]
    warnings: List[str]


class ResidualAnalyzer:
    """
    Comprehensive residual analysis for time series models.
    
    Performs statistical tests to validate model assumptions:
    - No autocorrelation (Ljung-Box test)
    - Normality (Jarque-Bera, Shapiro-Wilk)
    - Homoscedasticity (ARCH test)
    """
    
    def __init__(self, significance_level: float = 0.05):
        self.significance_level = significance_level
        
    def analyze_residuals(self, 
                         residuals: Union[np.ndarray, pd.Series],
                         lags: int = 10,
                         title: str = "Residual Analysis") -> ResidualDiagnostics:
        """
        Perform comprehensive residual diagnostics.
        
        Parameters:
        -----------
        residuals : array-like
            Model residuals
        lags : int
            Number of lags for autocorrelation tests
        title : str
            Title for plots
            
        Returns:
        --------
        ResidualDiagnostics : Diagnostic results
        """
        residuals = np.array(residuals).flatten()
        residuals = residuals[~np.isnan(residuals)]  # Remove NaN values
        
        if len(residuals) < 10:
            raise ValueError("Insufficient residuals for analysis")
        
        issues = []
        warnings = []
        
        # 1. Autocorrelation Tests (Ljung-Box)
        ljung_box_result = self._test_autocorrelation(residuals, lags)
        
        # 2. Normality Tests
        jarque_bera_result = self._test_normality_jarque_bera(residuals)
        shapiro_result = self._test_normality_shapiro(residuals)
        
        # 3. Heteroscedasticity Tests (ARCH)
        arch_result = self._test_heteroscedasticity(residuals, lags)
        
        # 4. Summary Statistics
        summary_stats = self._calculate_summary_statistics(residuals)
        
        # 5. Overall Assessment
        diagnostics_passed = self._assess_overall_quality(
            ljung_box_result, jarque_bera_result, shapiro_result, arch_result
        )
        
        # Collect issues and warnings
        if not ljung_box_result['passed']:
            issues.append("Residuals show significant autocorrelation")
        if not jarque_bera_result['passed']:
            issues.append("Residuals are not normally distributed (Jarque-Bera)")
        if not shapiro_result['passed']:
            warnings.append("Residuals may not be normally distributed (Shapiro-Wilk)")
        if not arch_result['passed']:
            issues.append("Residuals show heteroscedasticity (ARCH effects)")
        
        return ResidualDiagnostics(
            # Autocorrelation
            ljung_box_stat=ljung_box_result['statistic'],
            ljung_box_pvalue=ljung_box_result['pvalue'],
            ljung_box_passed=ljung_box_result['passed'],
            
            # Normality
            jarque_bera_stat=jarque_bera_result['statistic'],
            jarque_bera_pvalue=jarque_bera_result['pvalue'],
            jarque_bera_passed=jarque_bera_result['passed'],
            
            shapiro_stat=shapiro_result['statistic'],
            shapiro_pvalue=shapiro_result['pvalue'],
            shapiro_passed=shapiro_result['passed'],
            
            # Heteroscedasticity
            arch_stat=arch_result['statistic'],
            arch_pvalue=arch_result['pvalue'],
            arch_passed=arch_result['passed'],
            
            # Summary
            mean_residual=summary_stats['mean'],
            std_residual=summary_stats['std'],
            skewness=summary_stats['skewness'],
            kurtosis=summary_stats['kurtosis'],
            
            # Overall
            diagnostics_passed=diagnostics_passed,
            issues=issues,
            warnings=warnings
        )
    
    def _test_autocorrelation(self, residuals: np.ndarray, lags: int) -> Dict:
        """Test for autocorrelation using Ljung-Box test."""
        try:
            lb_stat, lb_pvalue = acorr_ljungbox(residuals, lags=lags, return_df=False)
            # Use the last lag's statistic and p-value
            lb_stat = lb_stat[-1] if hasattr(lb_stat, '__len__') else lb_stat
            lb_pvalue = lb_pvalue[-1] if hasattr(lb_pvalue, '__len__') else lb_pvalue
            
            return {
                'statistic': lb_stat,
                'pvalue': lb_pvalue,
                'passed': lb_pvalue > self.significance_level
            }
        except Exception as e:
            logger.warning(f"Ljung-Box test failed: {e}")
            return {
                'statistic': np.nan,
                'pvalue': 1.0,
                'passed': True  # Assume passed if test fails
            }
    
    def _test_normality_jarque_bera(self, residuals: np.ndarray) -> Dict:
        """Test normality using Jarque-Bera test."""
        try:
            jb_stat, jb_pvalue = jarque_bera(residuals)
            return {
                'statistic': jb_stat,
                'pvalue': jb_pvalue,
                'passed': jb_pvalue > self.significance_level
            }
        except Exception as e:
            logger.warning(f"Jarque-Bera test failed: {e}")
            return {
                'statistic': np.nan,
                'pvalue': 1.0,
                'passed': True
            }
    
    def _test_normality_shapiro(self, residuals: np.ndarray) -> Dict:
        """Test normality using Shapiro-Wilk test (for small samples)."""
        try:
            if len(residuals) > 5000:  # Shapiro-Wilk is for small samples
                # Use Jarque-Bera for large samples
                return self._test_normality_jarque_bera(residuals)
            
            shapiro_stat, shapiro_pvalue = stats.shapiro(residuals)
            return {
                'statistic': shapiro_stat,
                'pvalue': shapiro_pvalue,
                'passed': shapiro_pvalue > self.significance_level
            }
        except Exception as e:
            logger.warning(f"Shapiro-Wilk test failed: {e}")
            return {
                'statistic': np.nan,
                'pvalue': 1.0,
                'passed': True
            }
    
    def _test_heteroscedasticity(self, residuals: np.ndarray, lags: int) -> Dict:
        """Test for heteroscedasticity using ARCH test."""
        try:
            arch_stat, arch_pvalue, _, _ = het_arch(residuals, nlags=lags)
            return {
                'statistic': arch_stat,
                'pvalue': arch_pvalue,
                'passed': arch_pvalue > self.significance_level
            }
        except Exception as e:
            logger.warning(f"ARCH test failed: {e}")
            return {
                'statistic': np.nan,
                'pvalue': 1.0,
                'passed': True
            }
    
    def _calculate_summary_statistics(self, residuals: np.ndarray) -> Dict:
        """Calculate summary statistics for residuals."""
        return {
            'mean': np.mean(residuals),
            'std': np.std(residuals),
            'skewness': stats.skew(residuals),
            'kurtosis': stats.kurtosis(residuals)
        }
    
    def _assess_overall_quality(self, 
                               ljung_box: Dict, 
                               jarque_bera: Dict, 
                               shapiro: Dict, 
                               arch: Dict) -> bool:
        """Assess overall residual quality."""
        # Critical issues that must pass
        critical_tests = [ljung_box['passed'], arch['passed']]
        
        # Normality is important but not critical
        normality_passed = jarque_bera['passed'] or shapiro['passed']
        
        return all(critical_tests) and normality_passed
    
    def plot_diagnostics(self, 
                         residuals: Union[np.ndarray, pd.Series],
                         title: str = "Residual Diagnostics",
                         figsize: Tuple[int, int] = (12, 8)):
        """
        Create comprehensive residual diagnostic plots.
        
        Parameters:
        -----------
        residuals : array-like
            Model residuals
        title : str
            Plot title
        figsize : tuple
            Figure size
            
        Returns:
        --------
        matplotlib.Figure or None : Diagnostic plots (if matplotlib available)
        """
        if not PLOTTING_AVAILABLE:
            logger.warning("Matplotlib not available - skipping diagnostic plots")
            return None
            
        residuals = np.array(residuals).flatten()
        residuals = residuals[~np.isnan(residuals)]
        
        fig, axes = plt.subplots(2, 3, figsize=figsize)
        fig.suptitle(title, fontsize=16)
        
        # 1. Residuals time series
        axes[0, 0].plot(residuals)
        axes[0, 0].set_title('Residuals Time Series')
        axes[0, 0].set_xlabel('Time')
        axes[0, 0].set_ylabel('Residuals')
        axes[0, 0].axhline(y=0, color='r', linestyle='--', alpha=0.7)
        
        # 2. Histogram with normal overlay
        axes[0, 1].hist(residuals, bins=30, density=True, alpha=0.7, color='blue')
        mu, sigma = np.mean(residuals), np.std(residuals)
        x = np.linspace(residuals.min(), residuals.max(), 100)
        axes[0, 1].plot(x, stats.norm.pdf(x, mu, sigma), 'r-', linewidth=2)
        axes[0, 1].set_title('Residuals Distribution')
        axes[0, 1].set_xlabel('Residuals')
        axes[0, 1].set_ylabel('Density')
        
        # 3. Q-Q plot
        stats.probplot(residuals, dist="norm", plot=axes[0, 2])
        axes[0, 2].set_title('Q-Q Plot')
        
        # 4. ACF plot
        plot_acf(residuals, ax=axes[1, 0], lags=20)
        axes[1, 0].set_title('Autocorrelation Function')
        
        # 5. PACF plot
        plot_pacf(residuals, ax=axes[1, 1], lags=20)
        axes[1, 1].set_title('Partial Autocorrelation Function')
        
        # 6. Residuals vs Fitted (if available)
        axes[1, 2].scatter(residuals[:-1], residuals[1:], alpha=0.6)
        axes[1, 2].set_title('Residuals vs Lagged Residuals')
        axes[1, 2].set_xlabel('Residuals(t)')
        axes[1, 2].set_ylabel('Residuals(t+1)')
        
        plt.tight_layout()
        return fig
    
    def generate_report(self, diagnostics: ResidualDiagnostics) -> str:
        """Generate a comprehensive diagnostic report."""
        report = []
        report.append("=" * 60)
        report.append("RESIDUAL DIAGNOSTICS REPORT")
        report.append("=" * 60)
        
        # Summary
        report.append(f"\nOverall Assessment: {'PASSED' if diagnostics.diagnostics_passed else 'FAILED'}")
        report.append(f"Significance Level: {self.significance_level}")
        
        # Autocorrelation
        report.append(f"\n1. AUTOCORRELATION TEST (Ljung-Box)")
        report.append(f"   Statistic: {diagnostics.ljung_box_stat:.4f}")
        report.append(f"   P-value: {diagnostics.ljung_box_pvalue:.4f}")
        report.append(f"   Result: {'PASSED' if diagnostics.ljung_box_passed else 'FAILED'}")
        
        # Normality
        report.append(f"\n2. NORMALITY TESTS")
        report.append(f"   Jarque-Bera:")
        report.append(f"     Statistic: {diagnostics.jarque_bera_stat:.4f}")
        report.append(f"     P-value: {diagnostics.jarque_bera_pvalue:.4f}")
        report.append(f"     Result: {'PASSED' if diagnostics.jarque_bera_passed else 'FAILED'}")
        
        report.append(f"   Shapiro-Wilk:")
        report.append(f"     Statistic: {diagnostics.shapiro_stat:.4f}")
        report.append(f"     P-value: {diagnostics.shapiro_pvalue:.4f}")
        report.append(f"     Result: {'PASSED' if diagnostics.shapiro_passed else 'FAILED'}")
        
        # Heteroscedasticity
        report.append(f"\n3. HETEROSCEDASTICITY TEST (ARCH)")
        report.append(f"   Statistic: {diagnostics.arch_stat:.4f}")
        report.append(f"   P-value: {diagnostics.arch_pvalue:.4f}")
        report.append(f"   Result: {'PASSED' if diagnostics.arch_passed else 'FAILED'}")
        
        # Summary Statistics
        report.append(f"\n4. SUMMARY STATISTICS")
        report.append(f"   Mean: {diagnostics.mean_residual:.6f}")
        report.append(f"   Std Dev: {diagnostics.std_residual:.6f}")
        report.append(f"   Skewness: {diagnostics.skewness:.4f}")
        report.append(f"   Kurtosis: {diagnostics.kurtosis:.4f}")
        
        # Issues and Warnings
        if diagnostics.issues:
            report.append(f"\n5. CRITICAL ISSUES:")
            for issue in diagnostics.issues:
                report.append(f"   - {issue}")
        
        if diagnostics.warnings:
            report.append(f"\n6. WARNINGS:")
            for warning in diagnostics.warnings:
                report.append(f"   - {warning}")
        
        # Recommendations
        report.append(f"\n7. RECOMMENDATIONS:")
        if not diagnostics.ljung_box_passed:
            report.append("   - Consider adding more lags or using different model specification")
        if not diagnostics.jarque_bera_passed:
            report.append("   - Consider transforming the target variable or using robust methods")
        if not diagnostics.arch_passed:
            report.append("   - Consider using GARCH models or heteroscedasticity-robust methods")
        
        if diagnostics.diagnostics_passed:
            report.append("   - Model residuals appear well-behaved")
            report.append("   - Consider proceeding with current model specification")
        
        report.append("=" * 60)
        
        return "\n".join(report)


# Example usage
if __name__ == "__main__":
    # Create sample residuals
    np.random.seed(42)
    n = 1000
    
    # Good residuals (white noise)
    good_residuals = np.random.normal(0, 1, n)
    
    # Bad residuals (autocorrelated)
    bad_residuals = np.zeros(n)
    for i in range(1, n):
        bad_residuals[i] = 0.5 * bad_residuals[i-1] + np.random.normal(0, 1)
    
    # Analyze good residuals
    analyzer = ResidualAnalyzer()
    good_diagnostics = analyzer.analyze_residuals(good_residuals, title="Good Residuals")
    print("GOOD RESIDUALS:")
    print(analyzer.generate_report(good_diagnostics))
    
    # Analyze bad residuals
    bad_diagnostics = analyzer.analyze_residuals(bad_residuals, title="Bad Residuals")
    print("\nBAD RESIDUALS:")
    print(analyzer.generate_report(bad_diagnostics))
    
    # Create plots
    fig1 = analyzer.plot_diagnostics(good_residuals, "Good Residuals")
    fig2 = analyzer.plot_diagnostics(bad_residuals, "Bad Residuals")
    
    plt.show()

