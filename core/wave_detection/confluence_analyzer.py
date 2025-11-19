from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass
class ConfluenceSignal:
    symbol: str
    direction: str  # 'bullish' | 'bearish'
    confidence: float
    timeframes_aligned: List[str]
    pressure_score: float = 0.0
    entry_price: float = 0.0
    target_price: float = 0.0
    stop_loss: float = 0.0


class ConfluenceAnalyzer:
    """Analyze multi-timeframe wave outputs for directional confluence."""

    def __init__(self, symbol: str = ""):
        self.symbol = symbol

    def _last_direction(self, waves: List) -> str:
        if not waves:
            return 'none'
        return waves[-1].direction.value if hasattr(waves[-1].direction, 'value') else str(waves[-1].direction)

    def _is_bullish(self, waves: List) -> bool:
        return self._last_direction(waves) == 'up'

    def _is_bearish(self, waves: List) -> bool:
        return self._last_direction(waves) == 'down'

    def _get_recent_waves(self, waves: List, count: int) -> List:
        """Get the most recent N waves."""
        return waves[-count:] if waves else []

    def _is_directional_momentum(self, waves: List) -> bool:
        """Check if 2+ consecutive waves in same direction."""
        if len(waves) < 2:
            return False
        directions = [self._last_direction([w]) for w in waves]
        # At least 2 of last 3 in same direction
        return directions.count('up') >= 2 or directions.count('down') >= 2

    def _get_dominant_direction(self, waves: List) -> str:
        """Get the dominant direction from recent waves."""
        if not waves:
            return 'none'
        directions = [self._last_direction([w]) for w in waves]
        up_count = directions.count('up')
        down_count = directions.count('down')
        return 'up' if up_count > down_count else 'down'

    def _matches_direction(self, waves: List, target_direction: str) -> bool:
        """Check if recent waves match target direction."""
        if not waves:
            return False
        recent_direction = self._last_direction(waves)
        return recent_direction == target_direction

    def _avg_amplitude(self, waves: List) -> float:
        """Calculate average amplitude of waves."""
        if not waves:
            return 0.0
        amps = [getattr(w, 'amplitude', 0.0) for w in waves]
        return sum(amps) / len(amps) if amps else 0.0

    def _avg_momentum(self, waves: List) -> float:
        """Calculate average momentum of waves."""
        if not waves:
            return 0.0
        moms = [getattr(w, 'momentum', 0.0) for w in waves]
        return sum(moms) / len(moms) if moms else 0.0

    def _is_volume_increasing(self, waves_dict: Dict[str, List]) -> bool:
        """Check if volume is increasing across timeframes."""
        # Simple check: 4h volume > 1h volume > 10min volume
        vol_10min = self._avg_volume(waves_dict.get('10min', []))
        vol_1h = self._avg_volume(waves_dict.get('1h', []))
        vol_4h = self._avg_volume(waves_dict.get('4h', []))
        return vol_10min < vol_1h < vol_4h

    def _avg_volume(self, waves: List) -> float:
        """Calculate average volume from wave volume profiles."""
        if not waves:
            return 0.0
        vols = []
        for w in waves:
            vp = getattr(w, 'volume_profile', {})
            if vp:
                vols.extend(vp.values())
        return sum(vols) / len(vols) if vols else 0.0

    def _matches_direction_2tf(self, waves_a: List, waves_b: List) -> bool:
        """Check if the latest directions on two timeframes match."""
        if not waves_a or not waves_b:
            return False
        dir_a = self._last_direction([waves_a[-1]])
        dir_b = self._last_direction([waves_b[-1]])
        if dir_a == 'none' or dir_b == 'none':
            return False
        return dir_a == dir_b

    def _get_direction(self, waves: List) -> str:
        """Return 'bullish' or 'bearish' based on last wave direction."""
        last_dir = self._last_direction(waves)
        if last_dir == 'up':
            return 'bullish'
        if last_dir == 'down':
            return 'bearish'
        return 'none'

    def _pattern_quality(self, waves_dict: Dict[str, List]) -> float:
        """Calculate pattern quality score (0-1)."""
        score = 0.0
        for tf, waves in waves_dict.items():
            if not waves:
                continue
            # Check for clean wave patterns (no overlapping waves)
            recent = waves[-3:] if len(waves) >= 3 else waves
            if len(recent) >= 2:
                # Simple quality check: waves should have reasonable duration
                durations = [getattr(w, 'duration_hours', 0) for w in recent]
                avg_duration = sum(durations) / len(durations)
                if 4 <= avg_duration <= 48:  # Reasonable range
                    score += 0.25
        return min(score, 1.0)

    def _calculate_confidence(self, waves_dict: Dict[str, List]) -> float:
        # Simple heuristic: average of normalized last wave amplitudes across timeframes
        vals = []
        for tf, waves in waves_dict.items():
            if not waves:
                continue
            last = waves[-1]
            amp = getattr(last, 'amplitude', 0.0)
            vals.append(min(1.0, float(amp) / 10.0))
        return round(sum(vals) / len(vals), 3) if vals else 0.0

    def _calculate_pressure_score(self, waves_dict: Dict[str, List]) -> float:
        """
        0-100 score indicating strength of confluence
        
        Factors:
        - Amplitude increasing across timeframes (30 points)
        - Momentum accelerating (30 points)
        - Volume confirming (20 points)
        - Pattern quality (20 points)
        """
        score = 0.0
        
        # Amplitude progression
        amp_10min = self._avg_amplitude(waves_dict.get('10min', [])[-3:])
        amp_1h = self._avg_amplitude(waves_dict.get('1h', [])[-2:])
        amp_4h = self._avg_amplitude(waves_dict.get('4h', [])[-1:])
        
        if amp_10min < amp_1h < amp_4h:  # Building momentum
            score += 30
        
        # Momentum acceleration
        mom_10min = self._avg_momentum(waves_dict.get('10min', [])[-3:])
        mom_1h = self._avg_momentum(waves_dict.get('1h', [])[-2:])
        
        if mom_1h > mom_10min * 1.2:  # 1h momentum > 10min by 20%
            score += 30
        
        # Volume confirmation
        if self._is_volume_increasing(waves_dict):
            score += 20
        
        # Pattern quality
        quality = self._pattern_quality(waves_dict)
        score += quality * 20
        
        return min(score, 100.0)

    def _calculate_target(self, wave) -> float:
        """Calculate target price based on wave amplitude."""
        entry = getattr(wave, 'end_price', 0.0)
        amp = getattr(wave, 'amplitude', 0.0)
        direction = self._last_direction([wave])
        if direction == 'up':
            return entry + amp * 1.5  # 1.5x amplitude target
        else:
            return entry - amp * 1.5

    def _calculate_stop(self, wave) -> float:
        """Calculate stop loss based on wave amplitude."""
        entry = getattr(wave, 'end_price', 0.0)
        amp = getattr(wave, 'amplitude', 0.0)
        direction = self._last_direction([wave])
        if direction == 'up':
            return entry - amp * 0.5  # 0.5x amplitude stop
        else:
            return entry + amp * 0.5

    def _calculate_pressure_score_2tf(self, waves_dict: Dict[str, List]) -> float:
        """Simplified pressure score using only 1h and 4h timeframes (0-100)."""
        score = 0.0
        # Amplitude progression
        amp_1h = self._avg_amplitude(waves_dict.get('1h', [])[-2:])
        amp_4h = self._avg_amplitude(waves_dict.get('4h', [])[-1:])
        if amp_1h > 0 and amp_4h > amp_1h:
            score += 40
        # Momentum alignment
        mom_1h = self._avg_momentum(waves_dict.get('1h', [])[-2:])
        mom_4h = self._avg_momentum(waves_dict.get('4h', [])[-1:])
        if mom_4h >= mom_1h:
            score += 40
        # Pattern quality contribution (scaled)
        quality = self._pattern_quality({'1h': waves_dict.get('1h', []), '4h': waves_dict.get('4h', [])})
        score += min(20.0, quality * 20.0)
        return min(100.0, score)

    def detect_pressure_building(self, waves_dict: Dict[str, List]) -> List[ConfluenceSignal]:
        """
        Detect when momentum is building across timeframes.
        
        Pattern to find:
        1. 10min: 2-3 consecutive waves in same direction (early signal)
        2. 1h: Recent wave aligns with 10min direction (confirmation)
        3. 4h: Wave forming in same direction (major move incoming)
        """
        signals: List[ConfluenceSignal] = []
        
        # Check 10min momentum
        recent_10min = self._get_recent_waves(waves_dict.get('10min', []), count=3)
        if not self._is_directional_momentum(recent_10min):
            return signals  # No clear 10min trend
        
        direction_10min = self._get_dominant_direction(recent_10min)
        
        # Check 1h confirmation
        recent_1h = self._get_recent_waves(waves_dict.get('1h', []), count=2)
        if not self._matches_direction(recent_1h, direction_10min):
            return signals  # 1h doesn't confirm
        
        # Check 4h alignment
        recent_4h = self._get_recent_waves(waves_dict.get('4h', []), count=1)
        if not self._matches_direction(recent_4h, direction_10min):
            return signals  # 4h doesn't align
        
        # ALL 3 ALIGN - Generate signal!
        if recent_4h:
            signals.append(ConfluenceSignal(
                symbol=self.symbol,
                direction='bullish' if direction_10min == 'up' else 'bearish',
                confidence=self._calculate_confidence(waves_dict),
                timeframes_aligned=['10min', '1h', '4h'],
                pressure_score=self._calculate_pressure_score(waves_dict),
                entry_price=getattr(recent_4h[-1], 'end_price', 0.0),
                target_price=self._calculate_target(recent_4h[-1]),
                stop_loss=self._calculate_stop(recent_4h[-1])
            ))
        
        return signals

    def detect_confluence_flexible(self, waves_dict: Dict[str, List]) -> List[ConfluenceSignal]:
        """
        Detect confluence with flexible requirements:
        
        Priority 1: 10min + 1h + 4h (highest confidence)
        Priority 2: 1h + 4h (strong signal, no 10min needed)
        Priority 3: 10min + 1h (early warning, 4h pending)
        """
        signals: List[ConfluenceSignal] = []
        # Try full 3-timeframe confluence first
        full_signals = self.detect_pressure_building(waves_dict)
        if full_signals:
            for sig in full_signals:
                sig.confidence = 95
                sig.timeframes_aligned = ['10min', '1h', '4h']
                # Reuse existing pressure score
            signals.extend(full_signals)

        # Priority 2: 1h + 4h without 10min
        if self._matches_direction_2tf(waves_dict.get('1h', []), waves_dict.get('4h', [])):
            last_4h = waves_dict.get('4h', [])[-1] if waves_dict.get('4h', []) else None
            if last_4h is not None:
                signals.append(ConfluenceSignal(
                    symbol=self.symbol,
                    direction=self._get_direction([last_4h]),
                    timeframes_aligned=['1h', '4h'],
                    confidence=75,
                    pressure_score=self._calculate_pressure_score_2tf(waves_dict),
                    entry_price=getattr(last_4h, 'end_price', 0.0),
                    target_price=self._calculate_target(last_4h),
                    stop_loss=self._calculate_stop(last_4h)
                ))

        # Priority 3 could be added later if desired (10min + 1h)
        return signals

    def check_alignment(self, waves_dict: Dict[str, List]) -> List[ConfluenceSignal]:
        signals: List[ConfluenceSignal] = []
        tfs = ['10min', '1h', '4h']
        have_all = all(tf in waves_dict for tf in tfs)
        if not have_all:
            return signals

        if all(self._is_bullish(waves_dict[tf]) for tf in tfs):
            signals.append(ConfluenceSignal(
                symbol=self.symbol,
                direction='bullish',
                confidence=self._calculate_confidence(waves_dict),
                timeframes_aligned=tfs,
                pressure_score=self._calculate_pressure_score(waves_dict)
            ))
        elif all(self._is_bearish(waves_dict[tf]) for tf in tfs):
            signals.append(ConfluenceSignal(
                symbol=self.symbol,
                direction='bearish',
                confidence=self._calculate_confidence(waves_dict),
                timeframes_aligned=tfs,
                pressure_score=self._calculate_pressure_score(waves_dict)
            ))

        return signals


