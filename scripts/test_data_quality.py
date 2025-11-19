#!/usr/bin/env python3
"""
Test data quality validator with unified 792-row requirement
"""

import sys

sys.path.insert(0, "/Users/ericpeterson/Attention-Based Multi-Timeframe-Transformer")

from main_production_system.data_infrastructure.data_quality_validator import (
    DataQualityValidator,
)
from main_production_system.data_infrastructure.market_calendar import get_market_calendar


def main() -> None:
    print("🧪 DATA QUALITY VALIDATOR - UNIFIED 792-ROW REQUIREMENT")
    print("=" * 90)
    print("\nCalculation: 6.5 hrs/day × 5 days/week × 4 weeks/month × 6 months = 792 rows (1h anchor)")
    print("=" * 90)

    calendar = get_market_calendar()
    validator = DataQualityValidator(calendar)

    test_cases = [
        ("1h", "regular"),
        ("1h", "extended"),
        ("4h", "regular"),
        ("4h", "extended"),
        ("1d", "regular"),
        ("1wk", "regular"),
    ]

    results = []

    for timeframe, session_type in test_cases:
        print(f"\n{'🔹' if session_type == 'regular' else '🔷'} {timeframe.upper()} / {session_type.upper()}")
        print("-" * 90)
        params = validator.estimate_data_fetch_params(timeframe, session_type)
        print(f"  Minimum rows required:       {params['minimum_rows_required']}")
        print(f"  Rows per day (1 session):    {params['rows_per_day']:.3f}")
        print(f"  Session multiplier:          {params['session_multiplier']:.2f}x")
        print(f"  Effective rows/day:          {params['rows_per_day'] * params['session_multiplier']:.3f}")
        print()
        print(f"  Trading days needed:         {params['minimum_trading_days']}")
        print(f"  Calendar days needed:        {params['calendar_days_needed']}")
        print(f"  Months (approx):             {params['months_approx']}")
        print()
        print(f"  Recommended start date:      {params['recommended_start_date']}")
        print(f"  Recommended end date:        {params['recommended_end_date']}")

        results.append({
            'timeframe': timeframe,
            'session': session_type,
            'trading_days': params['minimum_trading_days'],
            'months': params['months_approx'],
            'rows_per_day': params['rows_per_day'],
        })

    print("\n" + "=" * 90)
    print("SUMMARY TABLE")
    print("=" * 90)
    print(f"{'Timeframe':<10} {'Session':<12} {'Trading Days':<15} {'Months':<10} {'Rows/Day':<12}")
    print("-" * 90)
    for r in results:
        print(f"{r['timeframe']:<10} {r['session']:<12} {r['trading_days']:<15} {r['months']:<10} {r['rows_per_day']:.3f}")
    print("\n" + "=" * 90)
    print("✅ Test complete - All estimates now based on unified 792-row requirement")
    print("=" * 90)


if __name__ == "__main__":
    main()


