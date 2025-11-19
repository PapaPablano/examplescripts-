"""Wave pattern recognition data models and enums.

This module defines the core data structures for wave pattern recognition,
including the Wave dataclass and related enums for wave classification.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Tuple

# Minimum duration requirements by timeframe
MIN_DURATION_SECONDS = {
    '1min': 60,       # At least 1 minute
    '5min': 300,      # At least 5 minutes
    '10min': 300,     # At least 5 minutes (REDUCED from 600)
    '15min': 900,     # At least 15 minutes
    '1h': 3600,       # At least 1 hour
    '4h': 14400,      # At least 4 hours
    '1d': 86400       # At least 1 day
}


class WaveDirection(Enum):
    """Enumeration of wave direction types."""
    UP = "up"
    DOWN = "down"
    SIDEWAYS = "sideways"


class VolumeTrend(Enum):
    """Enumeration of volume trend types."""
    INCREASING = "increasing"
    DECREASING = "decreasing"
    STABLE = "stable"


@dataclass
class Wave:
    """Represents a single wave pattern in price data.
    
    A wave is defined as a complete price movement from one extreme
    (peak or trough) to another, passing through the opposite extreme.
    
    Attributes:
        start_time: Timestamp when the wave begins
        end_time: Timestamp when the wave ends
        start_price: Price at wave start
        end_price: Price at wave end
        peak_price: Highest price during the wave
        trough_price: Lowest price during the wave
        duration_hours: Duration in hours (4h candles)
        amplitude: Price range (peak_price - trough_price)
        direction: Overall wave direction
        momentum: Price change per unit time
        timeframe: Timeframe this wave was detected on
        volume_profile: Volume data during the wave
        features: Extracted features for ML models
    """
    start_time: datetime
    end_time: datetime
    start_price: float
    end_price: float
    peak_price: float
    trough_price: float
    duration_hours: int
    amplitude: float
    direction: WaveDirection
    momentum: float
    timeframe: str = '4h'
    volume_profile: Dict[datetime, float] = field(default_factory=dict)
    features: Dict[str, float] = field(default_factory=dict)
    quality_score: float = 0.0
    
    def __post_init__(self) -> None:
        """Validate wave data after initialization."""
        if self.start_time >= self.end_time:
            raise ValueError("Wave start_time must be before end_time")
        
        if self.peak_price < self.trough_price:
            raise ValueError("Peak price must be >= trough price")
        
        if self.amplitude != self.peak_price - self.trough_price:
            raise ValueError("Amplitude must equal peak_price - trough_price")
        
        # Validate duration based on timeframe
        duration_seconds = (self.end_time - self.start_time).total_seconds()
        min_duration = MIN_DURATION_SECONDS.get(self.timeframe, 600)
        
        if duration_seconds < min_duration:
            raise ValueError(
                f"Wave too short for {self.timeframe}: "
                f"{duration_seconds/60:.1f}min < {min_duration/60:.1f}min"
            )
        
        if self.duration_hours <= 0:
            raise ValueError("Duration must be positive")
        # Compute quality score after validation
        self.quality_score = self._calculate_quality()

    def _calculate_quality(self) -> float:
        """Calculate wave quality score (0-100).
        
        Scoring factors:
        - Amplitude strength (0-40)
        - Duration appropriateness (0-30)
        - Trend consistency proxy (0-30)
        """
        score = 0.0
        # 1. Amplitude strength
        amplitude_pct = ((self.amplitude / self.start_price) * 100.0) if self.start_price else 0.0
        if self.timeframe == '4h':
            if amplitude_pct >= 3.0:
                score += 40
            elif amplitude_pct >= 2.0:
                score += 30
            elif amplitude_pct >= 1.0:
                score += 20
            else:
                score += 10
        elif self.timeframe == '1h':
            if amplitude_pct >= 1.5:
                score += 40
            elif amplitude_pct >= 1.0:
                score += 30
            else:
                score += 15
        else:
            # Default scaling for other timeframes
            if amplitude_pct >= 2.0:
                score += 35
            elif amplitude_pct >= 1.0:
                score += 25
            else:
                score += 10

        # 2. Duration appropriateness
        if self.timeframe == '4h':
            if 24 <= self.duration_hours <= 72:
                score += 30
            elif 12 <= self.duration_hours < 96:
                score += 20
            else:
                score += 10
        elif self.timeframe == '1h':
            if 4 <= self.duration_hours <= 12:
                score += 30
            elif 2 <= self.duration_hours < 24:
                score += 20
            else:
                score += 10
        else:
            # Generic duration reasonableness
            score += 20 if self.duration_hours > 0 else 0

        # 3. Trend consistency proxy (no series data here)
        # Use absolute momentum relative to price as a proxy
        momentum_pct_per_hour = (abs(self.momentum) / self.start_price * 100.0) if self.start_price else 0.0
        if momentum_pct_per_hour >= 0.1:
            score += 30
        elif momentum_pct_per_hour >= 0.05:
            score += 20
        else:
            score += 15

        return float(min(score, 100.0))
    
    @property
    def duration_4h_candles(self) -> int:
        """Duration in 4-hour candle periods."""
        return self.duration_hours // 4
    
    @property
    def amplitude_normalized(self) -> float:
        """Amplitude normalized by average price."""
        avg_price = (self.peak_price + self.trough_price) / 2
        return self.amplitude / avg_price if avg_price > 0 else 0.0
    
    @property
    def is_complete(self) -> bool:
        """Check if wave has both peak and trough."""
        return (self.peak_price > self.start_price and 
                self.peak_price > self.end_price and
                self.trough_price <= self.start_price and 
                self.trough_price <= self.end_price)
    
    def to_dict(self) -> Dict[str, any]:
        """Convert wave to dictionary for serialization."""
        return {
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat(),
            'start_price': self.start_price,
            'end_price': self.end_price,
            'peak_price': self.peak_price,
            'trough_price': self.trough_price,
            'duration_hours': self.duration_hours,
            'amplitude': self.amplitude,
            'direction': self.direction.value,
            'momentum': self.momentum,
            'volume_profile': {k.isoformat(): v for k, v in self.volume_profile.items()},
            'features': self.features
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, any]) -> Wave:
        """Create wave from dictionary."""
        # Parse datetime strings
        start_time = datetime.fromisoformat(data['start_time'])
        end_time = datetime.fromisoformat(data['end_time'])
        
        # Parse volume profile
        volume_profile = {
            datetime.fromisoformat(k): v 
            for k, v in data.get('volume_profile', {}).items()
        }
        
        return cls(
            start_time=start_time,
            end_time=end_time,
            start_price=data['start_price'],
            end_price=data['end_price'],
            peak_price=data['peak_price'],
            trough_price=data['trough_price'],
            duration_hours=data['duration_hours'],
            amplitude=data['amplitude'],
            direction=WaveDirection(data['direction']),
            momentum=data['momentum'],
            volume_profile=volume_profile,
            features=data.get('features', {})
        )


@dataclass
class PeakTrough:
    """Represents a single peak or trough in price data.
    
    Attributes:
        timestamp: Time of the peak/trough
        price: Price at the peak/trough
        type: Whether this is a 'peak' or 'trough'
        prominence: Prominence score from scipy.signal.find_peaks
    """
    timestamp: datetime
    price: float
    type: str  # 'peak' or 'trough'
    prominence: float
    
    def __post_init__(self) -> None:
        """Validate peak/trough data."""
        if self.type not in ['peak', 'trough']:
            raise ValueError("Type must be 'peak' or 'trough'")
        
        if self.prominence < 0:
            raise ValueError("Prominence must be non-negative")


@dataclass
class WavePattern:
    """Represents a collection of related waves forming a pattern.
    
    Attributes:
        waves: List of waves in the pattern
        pattern_type: Type of pattern (e.g., 'head_and_shoulders')
        confidence: Confidence score for pattern recognition
        start_time: Pattern start time
        end_time: Pattern end time
    """
    waves: List[Wave]
    pattern_type: str
    confidence: float
    start_time: datetime
    end_time: datetime
    
    def __post_init__(self) -> None:
        """Validate pattern data."""
        if not self.waves:
            raise ValueError("Pattern must contain at least one wave")
        
        if not (0.0 <= self.confidence <= 1.0):
            raise ValueError("Confidence must be between 0 and 1")
        
        if self.start_time >= self.end_time:
            raise ValueError("Pattern start_time must be before end_time")
    
    @property
    def total_amplitude(self) -> float:
        """Total amplitude across all waves in pattern."""
        return sum(wave.amplitude for wave in self.waves)
    
    @property
    def total_duration(self) -> int:
        """Total duration in hours across all waves."""
        return sum(wave.duration_hours for wave in self.waves)
    
    @property
    def wave_count(self) -> int:
        """Number of waves in the pattern."""
        return len(self.waves)
