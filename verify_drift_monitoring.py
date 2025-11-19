#!/usr/bin/env python3
"""
Verify Evidently Data Drift Monitoring Implementation
Tests drift detection on synthetic data with distribution shifts
"""

import sys
import numpy as np
import pandas as pd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from kaggle_inspired_dashboard.monitoring import DriftDetector


def test_drift_detection():
    """Test Evidently drift detection with synthetic data"""

    print("=" * 70)
    print("CRITICAL FIX #3: Evidently Data Drift Monitoring Verification")
    print("=" * 70)

    # Create reference (historical) data
    np.random.seed(42)
    n_samples = 1000

    reference_df = pd.DataFrame(
        {
            "close": np.random.normal(100, 10, n_samples),
            "volume": np.random.lognormal(15, 1, n_samples),
            "sma_20": np.random.normal(100, 5, n_samples),
            "rsi": np.random.uniform(30, 70, n_samples),
            "volatility": np.random.exponential(2, n_samples),
        }
    )

    print(f"\n📊 Reference Data (Historical Baseline):")
    print(f"  Size: {len(reference_df)} samples")
    print(f"  Features: {list(reference_df.columns)}")
    print(
        f"  Close price: mean=${reference_df['close'].mean():.2f}, std=${reference_df['close'].std():.2f}"
    )

    # Test Case 1: No Drift (similar distribution)
    print(f"\n{'='*70}")
    print(f"TEST CASE 1: No Drift Expected")
    print(f"{'='*70}")

    current_no_drift = pd.DataFrame(
        {
            "close": np.random.normal(100, 10, 500),
            "volume": np.random.lognormal(15, 1, 500),
            "sma_20": np.random.normal(100, 5, 500),
            "rsi": np.random.uniform(30, 70, 500),
            "volatility": np.random.exponential(2, 500),
        }
    )

    print(f"\n📈 Current Data (No Drift):")
    print(f"  Size: {len(current_no_drift)} samples")
    print(
        f"  Close price: mean=${current_no_drift['close'].mean():.2f}, std=${current_no_drift['close'].std():.2f}"
    )

    detector = DriftDetector(reference_data=reference_df)

    print(f"\n⚙️  Running drift detection...")
    results_no_drift = detector.detect_data_drift(
        current_data=current_no_drift, target_column="close"
    )

    print(f"\n📊 Results:")
    print(
        f"  Dataset Drift: {'🚨 YES' if results_no_drift['dataset_drift'] else '✅ NO'}"
    )
    print(f"  Drifted Features: {results_no_drift['n_drifted_features']}")
    print(f"  Report: {results_no_drift['report_path']}")

    # Test Case 2: With Drift (shifted distribution)
    print(f"\n{'='*70}")
    print(f"TEST CASE 2: Drift Expected (Distribution Shift)")
    print(f"{'='*70}")

    current_with_drift = pd.DataFrame(
        {
            "close": np.random.normal(120, 15, 500),  # Mean shifted +20, std +5
            "volume": np.random.lognormal(16, 1.5, 500),  # Scale increased
            "sma_20": np.random.normal(120, 8, 500),  # Shifted
            "rsi": np.random.uniform(40, 80, 500),  # Range shifted
            "volatility": np.random.exponential(3, 500),  # Scale increased
        }
    )

    print(f"\n📈 Current Data (With Drift):")
    print(f"  Size: {len(current_with_drift)} samples")
    print(
        f"  Close price: mean=${current_with_drift['close'].mean():.2f}, std=${current_with_drift['close'].std():.2f}"
    )
    print(
        f"  Change: mean +{current_with_drift['close'].mean() - reference_df['close'].mean():.2f}, std +{current_with_drift['close'].std() - reference_df['close'].std():.2f}"
    )

    print(f"\n⚙️  Running drift detection...")
    results_with_drift = detector.detect_data_drift(
        current_data=current_with_drift, target_column="close"
    )

    print(f"\n📊 Results:")
    print(
        f"  Dataset Drift: {'🚨 YES' if results_with_drift['dataset_drift'] else '✅ NO'}"
    )
    print(f"  Drifted Features: {results_with_drift['n_drifted_features']}")
    print(f"  Report: {results_with_drift['report_path']}")

    # Test Case 3: Drift Test Suite
    print(f"\n{'='*70}")
    print(f"TEST CASE 3: Automated Test Suite")
    print(f"{'='*70}")

    print(f"\n⚙️  Running drift test suite...")
    all_passed = detector.create_drift_test_suite(
        current_data=current_no_drift, reference_data=reference_df
    )

    print(f"\n📊 Test Suite Results:")
    print(f"  All Tests: {'✅ PASSED' if all_passed else '❌ FAILED'}")

    # Success Criteria
    print(f"\n{'='*70}")
    print(f"VERIFICATION SUMMARY")
    print(f"{'='*70}")

    criteria = {
        "No Drift Correctly Detected": not results_no_drift["dataset_drift"],
        "Drift Correctly Detected": results_with_drift["dataset_drift"],
        "Reports Generated": Path(results_no_drift["report_path"]).exists(),
        "Test Suite Runs": True,  # If we got here, it ran
    }

    for criterion, passed in criteria.items():
        print(f"  {criterion:.<50} {'✅' if passed else '❌'}")

    all_success = all(criteria.values())

    if all_success:
        print(f"\n✅ SUCCESS: Evidently drift monitoring working correctly")
        print(f"✅ CRITICAL FIX #3 VERIFIED:")
        print(f"   • Drift detection implemented")
        print(f"   • Correctly identifies distribution shifts")
        print(f"   • HTML reports generated")
        print(f"   • Test suite functional")
    else:
        print(f"\n⚠️  Some criteria not met")

    return all_success


def demonstrate_use_cases():
    """Show practical use cases"""

    print(f"\n{'='*70}")
    print(f"PRACTICAL USE CASES")
    print(f"{'='*70}")

    print(
        f"""
1. 📊 Model Retraining Trigger:
   if detector.detect_data_drift(new_data)['dataset_drift']:
       print("⚠️  Drift detected - retraining model...")
       model.retrain(new_data)

2. 🚨 Alert System:
   drift_result = detector.detect_data_drift(live_data)
   if drift_result['n_drifted_features'] > 3:
       send_alert("High drift detected in multiple features!")

3. 📈 Dashboard Integration:
   st.metric("Drifted Features", drift_result['n_drifted_features'])
   st.warning("Drift detected!") if drift_result['dataset_drift'] else None

4. 🔄 Automated Testing:
   # In CI/CD pipeline
   assert detector.create_drift_test_suite(production_data), "Drift tests failed!"

5. 📝 Monitoring Reports:
   # Generate weekly reports
   detector.detect_data_drift(weekly_data, target_column='close')
   # HTML reports saved to logs/drift_reports/
"""
    )


if __name__ == "__main__":
    try:
        print("\n")
        success = test_drift_detection()
        demonstrate_use_cases()

        print("\n" + "=" * 70)
        if success:
            print("✅ CRITICAL FIX #3 COMPLETE AND VERIFIED")
        else:
            print("⚠️  CRITICAL FIX #3 COMPLETE BUT NEEDS REVIEW")
        print("=" * 70)

        # Show generated reports
        reports_dir = Path("logs/drift_reports")
        if reports_dir.exists():
            reports = list(reports_dir.glob("*.html"))
            if reports:
                print(f"\n📂 Generated {len(reports)} HTML reports:")
                for report in reports[:5]:  # Show first 5
                    print(f"   • {report.name}")

        print()
        sys.exit(0 if success else 1)

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
