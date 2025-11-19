from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from core.wave_models import MIN_DURATION_SECONDS, Wave, WaveDirection


def test_min_duration_seconds_10min_relaxed():
    assert MIN_DURATION_SECONDS['10min'] == 300


def test_wave_allows_5min_duration_for_10min_timeframe():
    start = datetime(2025, 1, 1, 10, 0, 0)
    end = start + timedelta(seconds=300)
    wave = Wave(
        start_time=start,
        end_time=end,
        start_price=100.0,
        end_price=101.0,
        peak_price=102.0,
        trough_price=99.0,
        duration_hours=1,
        amplitude=3.0,
        direction=WaveDirection.UP,
        momentum=0.5,
        timeframe='10min',
    )
    assert wave.timeframe == '10min'


def test_wave_rejects_below_5min_for_10min_timeframe():
    start = datetime(2025, 1, 1, 10, 0, 0)
    end = start + timedelta(seconds=299)
    with pytest.raises(ValueError):
        _ = Wave(
            start_time=start,
            end_time=end,
            start_price=100.0,
            end_price=101.0,
            peak_price=102.0,
            trough_price=99.0,
            duration_hours=1,
            amplitude=3.0,
            direction=WaveDirection.UP,
            momentum=0.5,
            timeframe='10min',
        )


