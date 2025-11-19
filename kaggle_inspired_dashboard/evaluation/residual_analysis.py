"""
Residual Analysis with ACF/PACF Plots
Blueprint Section 5.1: Tertiary Level - Residual Analysis

Checks:
- Residual distribution plot
- ACF/PACF plots (autocorrelation)
- Residuals over time (drift detection)
"""

import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.stattools import acf, pacf
from scipy import stats
import logging

logger = logging.getLogger(__name__)


class ResidualAnalyzer:
    """
    Analyze model residuals for diagnostics
    """

    def __init__(self, y_true: np.ndarray, y_pred: np.ndarray):
        """
        Args:
            y_true: Actual values
            y_pred: Predicted values
        """
        self.y_true = y_true
        self.y_pred = y_pred
        self.residuals = y_true - y_pred

    def summary_statistics(self) -> dict:
        """Calculate residual statistics"""

        stats_dict = {
            "mean": float(np.mean(self.residuals)),
            "std": float(np.std(self.residuals)),
            "min": float(np.min(self.residuals)),
            "max": float(np.max(self.residuals)),
            "skewness": float(stats.skew(self.residuals)),
            "kurtosis": float(stats.kurtosis(self.residuals)),
            "mean_absolute": float(np.mean(np.abs(self.residuals))),
        }

        # Normality test (Shapiro-Wilk)
        if len(self.residuals) <= 5000:
            stat, p_value = stats.shapiro(self.residuals)
            stats_dict["shapiro_stat"] = float(stat)
            stats_dict["shapiro_pvalue"] = float(p_value)
            stats_dict["is_normal"] = p_value > 0.05

        return stats_dict

    def ljung_box_test(self, lags: int = 20) -> dict:
        """
        Ljung-Box test for autocorrelation

        Returns:
            Dict with test statistics
        """

        result = acorr_ljungbox(self.residuals, lags=lags, return_df=True)

        # Check if any lag has significant autocorrelation
        has_autocorr = (result["lb_pvalue"] < 0.05).any()

        return {
            "has_autocorrelation": bool(has_autocorr),
            "first_significant_lag": (
                int(result[result["lb_pvalue"] < 0.05].index[0])
                if has_autocorr
                else None
            ),
            "test_results": result,
        }

    def plot_residuals(self) -> go.Figure:
        """
        Create comprehensive residual diagnostic plots

        Returns:
            Plotly figure with 4 subplots
        """

        fig = make_subplots(
            rows=2,
            cols=2,
            subplot_titles=(
                "Residuals Over Time",
                "Residual Distribution",
                "ACF (Autocorrelation)",
                "PACF (Partial Autocorrelation)",
            ),
            specs=[[{}, {}], [{}, {}]],
        )

        # 1. Residuals over time
        fig.add_trace(
            go.Scatter(
                y=self.residuals,
                mode="lines",
                name="Residuals",
                line=dict(color="#2196F3"),
            ),
            row=1,
            col=1,
        )
        fig.add_hline(y=0, line_dash="dash", line_color="red", row=1, col=1)

        # 2. Residual distribution (histogram + normal curve)
        fig.add_trace(
            go.Histogram(
                x=self.residuals,
                name="Distribution",
                nbinsx=50,
                marker_color="#2196F3",
                opacity=0.7,
            ),
            row=1,
            col=2,
        )

        # Add normal distribution overlay
        mu, sigma = np.mean(self.residuals), np.std(self.residuals)
        x_norm = np.linspace(mu - 3 * sigma, mu + 3 * sigma, 100)
        y_norm = (
            stats.norm.pdf(x_norm, mu, sigma)
            * len(self.residuals)
            * (self.residuals.max() - self.residuals.min())
            / 50
        )

        fig.add_trace(
            go.Scatter(
                x=x_norm,
                y=y_norm,
                mode="lines",
                name="Normal",
                line=dict(color="red", dash="dash"),
            ),
            row=1,
            col=2,
        )

        # 3. ACF plot
        acf_vals = acf(self.residuals, nlags=40)
        fig.add_trace(
            go.Bar(y=acf_vals, name="ACF", marker_color="#2196F3"), row=2, col=1
        )

        # Add confidence interval
        conf_int = 1.96 / np.sqrt(len(self.residuals))
        fig.add_hline(y=conf_int, line_dash="dash", line_color="red", row=2, col=1)
        fig.add_hline(y=-conf_int, line_dash="dash", line_color="red", row=2, col=1)

        # 4. PACF plot
        pacf_vals = pacf(self.residuals, nlags=40)
        fig.add_trace(
            go.Bar(y=pacf_vals, name="PACF", marker_color="#4CAF50"), row=2, col=2
        )
        fig.add_hline(y=conf_int, line_dash="dash", line_color="red", row=2, col=2)
        fig.add_hline(y=-conf_int, line_dash="dash", line_color="red", row=2, col=2)

        # Update layout
        fig.update_layout(
            height=800, showlegend=False, title_text="Residual Analysis Dashboard"
        )

        fig.update_xaxes(title_text="Time", row=1, col=1)
        fig.update_yaxes(title_text="Residual", row=1, col=1)
        fig.update_xaxes(title_text="Residual Value", row=1, col=2)
        fig.update_yaxes(title_text="Frequency", row=1, col=2)
        fig.update_xaxes(title_text="Lag", row=2, col=1)
        fig.update_yaxes(title_text="Correlation", row=2, col=1)
        fig.update_xaxes(title_text="Lag", row=2, col=2)
        fig.update_yaxes(title_text="Correlation", row=2, col=2)

        return fig

    def generate_report(self) -> str:
        """Generate text report of residual analysis"""

        stats_dict = self.summary_statistics()
        ljung_box = self.ljung_box_test()

        report = f"""
## Residual Analysis Report

### Summary Statistics
- Mean: {stats_dict['mean']:.6f} (should be ~0)
- Std Dev: {stats_dict['std']:.4f}
- Skewness: {stats_dict['skewness']:.4f} (should be ~0)
- Kurtosis: {stats_dict['kurtosis']:.4f} (should be ~0)

### Normality Test (Shapiro-Wilk)
- Test Statistic: {stats_dict.get('shapiro_stat', 'N/A')}
- P-value: {stats_dict.get('shapiro_pvalue', 'N/A')}
- Normal Distribution: {"✓ Yes" if stats_dict.get('is_normal', False) else "✗ No"}

### Autocorrelation Test (Ljung-Box)
- Autocorrelation Detected: {"✗ Yes" if ljung_box['has_autocorrelation'] else "✓ No"}
- First Significant Lag: {ljung_box['first_significant_lag'] if ljung_box['first_significant_lag'] else 'None'}

### Interpretation
"""

        # Add interpretations
        if abs(stats_dict["mean"]) < 0.01:
            report += "✓ Residuals are centered near zero (unbiased)\n"
        else:
            report += "⚠ Residuals have non-zero mean (bias detected)\n"

        if abs(stats_dict["skewness"]) < 0.5:
            report += "✓ Residuals are symmetric\n"
        else:
            report += "⚠ Residuals are skewed\n"

        if not ljung_box["has_autocorrelation"]:
            report += "✓ No autocorrelation (model captured patterns well)\n"
        else:
            report += "⚠ Autocorrelation detected (model missed some patterns)\n"

        return report
