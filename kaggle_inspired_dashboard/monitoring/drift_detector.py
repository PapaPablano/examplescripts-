"""
Data & Model Drift Detection
Blueprint Section 1.1: Monitoring Layer - Data drift detection

Simplified version using statistical tests (K-S test)
Compatible with any environment, no external monitoring tools required
"""

import pandas as pd
import numpy as np
from pathlib import Path
import logging
from datetime import datetime
from typing import Optional, Dict, List
from scipy.stats import ks_2samp
import json

logger = logging.getLogger(__name__)


class DriftDetector:
    """
    Monitor data and model drift using statistical tests

    Detects:
    - Feature drift (distribution changes via Kolmogorov-Smirnov test)
    - Target drift (price behavior changes)
    - Data quality issues
    """

    def __init__(
        self, reference_data: Optional[pd.DataFrame] = None, threshold: float = 0.05
    ):
        """
        Args:
            reference_data: Historical baseline data for comparison
            threshold: P-value threshold for drift detection (default: 0.05)
        """
        self.reference_data = reference_data
        self.threshold = threshold
        self.reports_dir = Path("logs/drift_reports")
        self.reports_dir.mkdir(parents=True, exist_ok=True)

        logger.info("✓ DriftDetector initialized")

    def detect_data_drift(
        self,
        current_data: pd.DataFrame,
        reference_data: Optional[pd.DataFrame] = None,
        target_column: str = "close",
    ) -> Dict:
        """
        Detect drift in features and target using statistical tests

        Args:
            current_data: Recent data to check
            reference_data: Baseline data (uses stored if None)
            target_column: Target variable name

        Returns:
            Dict with drift detection results
        """

        if reference_data is None:
            reference_data = self.reference_data

        if reference_data is None:
            raise ValueError("No reference data provided!")

        logger.info(
            f"Checking drift: Reference={len(reference_data)}, Current={len(current_data)}"
        )

        # Get numeric columns
        numeric_cols = [
            col
            for col in current_data.columns
            if pd.api.types.is_numeric_dtype(current_data[col])
            and col in reference_data.columns
        ]

        drift_results = {}
        drifted_features = []

        # Test each feature for drift using Kolmogorov-Smirnov test
        for col in numeric_cols:
            try:
                ref_values = reference_data[col].dropna()
                cur_values = current_data[col].dropna()

                if len(ref_values) > 0 and len(cur_values) > 0:
                    statistic, p_value = ks_2samp(ref_values, cur_values)

                    is_drifted = p_value < self.threshold
                    if is_drifted:
                        drifted_features.append(col)

                    drift_results[col] = {
                        "statistic": float(statistic),
                        "p_value": float(p_value),
                        "drifted": is_drifted,
                        "ref_mean": float(ref_values.mean()),
                        "cur_mean": float(cur_values.mean()),
                        "ref_std": float(ref_values.std()),
                        "cur_std": float(cur_values.std()),
                    }

            except Exception as e:
                logger.warning(f"Could not test drift for {col}: {e}")
                drift_results[col] = {"error": str(e)}

        # Overall dataset drift
        dataset_drift = len(drifted_features) > 0
        drift_percentage = (
            (len(drifted_features) / len(numeric_cols) * 100) if numeric_cols else 0
        )

        # Generate HTML report
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = self.reports_dir / f"drift_report_{timestamp}.html"

        self._generate_html_report(
            drift_results,
            drifted_features,
            dataset_drift,
            reference_data,
            current_data,
            report_path,
        )

        logger.info(f"✓ Drift report saved: {report_path}")

        if dataset_drift:
            logger.warning(
                f"⚠️  DRIFT DETECTED: {len(drifted_features)} features drifted ({drift_percentage:.1f}%)"
            )
        else:
            logger.info(f"✓ No drift detected")

        return {
            "dataset_drift": dataset_drift,
            "n_drifted_features": len(drifted_features),
            "drifted_features": drifted_features,
            "drift_percentage": drift_percentage,
            "report_path": str(report_path),
            "feature_drift_details": drift_results,
        }

    def _generate_html_report(
        self,
        drift_results: Dict,
        drifted_features: List[str],
        dataset_drift: bool,
        reference_data: pd.DataFrame,
        current_data: pd.DataFrame,
        report_path: Path,
    ):
        """Generate HTML drift report"""

        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Data Drift Report</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                h1 {{ color: {'#d32f2f' if dataset_drift else '#388e3c'}; }}
                table {{ border-collapse: collapse; width: 100%; margin-top: 20px; }}
                th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                th {{ background-color: #f2f2f2; }}
                .drifted {{ background-color: #ffebee; }}
                .summary {{ background-color: #e3f2fd; padding: 15px; border-radius: 5px; margin: 20px 0; }}
            </style>
        </head>
        <body>
            <h1>{'⚠️ Data Drift Detected' if dataset_drift else '✅ No Data Drift'}</h1>

            <div class="summary">
                <h2>Summary</h2>
                <p><strong>Reference Data:</strong> {len(reference_data)} samples</p>
                <p><strong>Current Data:</strong> {len(current_data)} samples</p>
                <p><strong>Features Tested:</strong> {len(drift_results)}</p>
                <p><strong>Drifted Features:</strong> {len(drifted_features)}</p>
                <p><strong>Drift Threshold:</strong> p-value < {self.threshold}</p>
            </div>

            <h2>Feature Drift Details</h2>
            <table>
                <tr>
                    <th>Feature</th>
                    <th>Status</th>
                    <th>P-Value</th>
                    <th>KS Statistic</th>
                    <th>Ref Mean</th>
                    <th>Cur Mean</th>
                    <th>Ref Std</th>
                    <th>Cur Std</th>
                </tr>
        """

        for feature, result in sorted(drift_results.items()):
            if "error" in result:
                continue

            row_class = "drifted" if result["drifted"] else ""
            status = "🚨 DRIFT" if result["drifted"] else "✅ OK"

            html += f"""
                <tr class="{row_class}">
                    <td><strong>{feature}</strong></td>
                    <td>{status}</td>
                    <td>{result['p_value']:.4f}</td>
                    <td>{result['statistic']:.4f}</td>
                    <td>{result['ref_mean']:.2f}</td>
                    <td>{result['cur_mean']:.2f}</td>
                    <td>{result['ref_std']:.2f}</td>
                    <td>{result['cur_std']:.2f}</td>
                </tr>
            """

        html += """
            </table>
            <p style="margin-top: 20px; color: #666;">
                <small>Generated using Kolmogorov-Smirnov test for distribution comparison</small>
            </p>
        </body>
        </html>
        """

        with open(report_path, "w") as f:
            f.write(html)

    def create_drift_test_suite(
        self, current_data: pd.DataFrame, reference_data: Optional[pd.DataFrame] = None
    ) -> bool:
        """
        Run automated drift tests (pass/fail)

        Returns:
            True if all tests pass, False otherwise
        """

        if reference_data is None:
            reference_data = self.reference_data

        if reference_data is None:
            raise ValueError("No reference data provided!")

        tests_passed = []
        tests_failed = []

        # Test 1: Check for excessive missing values
        missing_threshold = 0.3
        for col in current_data.columns:
            if col in reference_data.columns:
                ref_missing = reference_data[col].isna().mean()
                cur_missing = current_data[col].isna().mean()

                if cur_missing > ref_missing * 2 and cur_missing > missing_threshold:
                    tests_failed.append(
                        f"Excessive missing values in {col}: {cur_missing:.1%}"
                    )
                else:
                    tests_passed.append(f"Missing values OK for {col}")

        # Test 2: Check for duplicate rows
        ref_dup_rate = reference_data.duplicated().mean()
        cur_dup_rate = current_data.duplicated().mean()

        if cur_dup_rate > ref_dup_rate * 2 and cur_dup_rate > 0.05:
            tests_failed.append(f"Excessive duplicates: {cur_dup_rate:.1%}")
        else:
            tests_passed.append("Duplicate rate OK")

        # Test 3: Check for drift
        drift_result = self.detect_data_drift(current_data, reference_data)
        if drift_result["drift_percentage"] > 50:
            tests_failed.append(
                f"High drift: {drift_result['drift_percentage']:.1f}% of features"
            )
        else:
            tests_passed.append(f"Drift OK: {drift_result['drift_percentage']:.1f}%")

        # Save test results
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        test_path = self.reports_dir / f"drift_tests_{timestamp}.json"

        with open(test_path, "w") as f:
            json.dump(
                {
                    "timestamp": timestamp,
                    "tests_passed": tests_passed,
                    "tests_failed": tests_failed,
                    "all_passed": len(tests_failed) == 0,
                },
                f,
                indent=2,
            )

        all_passed = len(tests_failed) == 0

        if all_passed:
            logger.info(f"✓ All {len(tests_passed)} drift tests passed")
        else:
            logger.warning(f"⚠️  {len(tests_failed)} tests failed: {tests_failed}")

        return all_passed
