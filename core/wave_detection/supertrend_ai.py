"""
SuperTrend with Adaptive Multiplier Clustering
Integrated into wave detection feature engineering
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple, List

import numpy as np
import pandas as pd


@dataclass
class SuperTrendConfig:
    length: int = 10
    min_mult: float = 1.0
    max_mult: float = 6.0
    step: float = 0.5
    perf_alpha: float = 0.94
    window: int = 200


class AdaptiveSuperTrend:
    """
    Adaptive SuperTrend with dynamic multiplier clustering.
    Replaces traditional moving averages with AI-optimized trend detection.
    """

    def __init__(self, config: SuperTrendConfig | None = None) -> None:
        self.config = config or SuperTrendConfig()

    def compute_atr(self, df: pd.DataFrame) -> pd.Series:
        """Calculate Average True Range."""
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)

        prev_close = close.shift(1)
        tr1 = high - low
        tr2 = (high - prev_close).abs()
        tr3 = (low - prev_close).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

        atr = tr.ewm(
            alpha=1.0 / self.config.length,
            adjust=False,
            min_periods=self.config.length,
        ).mean()

        return atr

    def supertrend_for_multiplier(
        self, df: pd.DataFrame, atr: pd.Series, mult: float
    ) -> Tuple[pd.Series, pd.Series]:
        """
        Calculate SuperTrend for a specific multiplier.

        Returns:
            - trend_dir: +1 for uptrend, -1 for downtrend
            - band: active support/resistance line
        """
        hl2 = (df["high"] + df["low"]) / 2.0
        basic_upper = hl2 + mult * atr
        basic_lower = hl2 - mult * atr

        upper = basic_upper.copy()
        lower = basic_lower.copy()

        # Refine bands (prevent aggressive flips)
        for i in range(1, len(df)):
            if df["close"].iloc[i - 1] > upper.iloc[i]:
                upper.iloc[i] = min(basic_upper.iloc[i], upper.iloc[i - 1])
            else:
                upper.iloc[i] = basic_upper.iloc[i]

            if df["close"].iloc[i - 1] < lower.iloc[i]:
                lower.iloc[i] = max(basic_lower.iloc[i], lower.iloc[i - 1])
            else:
                lower.iloc[i] = basic_lower.iloc[i]

        trend_dir = pd.Series(index=df.index, dtype=float)
        band = pd.Series(index=df.index, dtype=float)

        # Initialize
        trend_dir.iloc[:] = 1.0
        band.iloc[:] = lower.iloc[:]

        for i in range(1, len(df)):
            if df["close"].iloc[i] > upper.iloc[i - 1]:
                trend_dir.iloc[i] = 1.0
            elif df["close"].iloc[i] < lower.iloc[i - 1]:
                trend_dir.iloc[i] = -1.0
            else:
                trend_dir.iloc[i] = trend_dir.iloc[i - 1]

            band.iloc[i] = lower.iloc[i] if trend_dir.iloc[i] > 0 else upper.iloc[i]

        return trend_dir.astype(int), band

    def performance_score(self, close: pd.Series, trend_dir: pd.Series) -> pd.Series:
        """
        Calculate exponentially-decayed performance score.
        Measures how well trend direction predicts next-period returns.
        """
        ret = close.pct_change().fillna(0.0)
        signed = (np.sign(ret) == trend_dir.shift(1)).astype(float).fillna(0.0)

        score = signed.ewm(
            alpha=1.0 - self.config.perf_alpha,
            adjust=False,
            min_periods=self.config.window,
        ).mean()

        return score

    def generate_multiplier_grid(self) -> List[float]:
        """Generate grid of ATR multipliers to test."""
        grid: List[float] = []
        current = float(self.config.min_mult)
        while current <= float(self.config.max_mult) + 1e-9:
            grid.append(round(current, 6))
            current += self.config.step
        return grid

    def compute_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute adaptive SuperTrend features.

        Returns DataFrame with 8 SuperTrend features.
        """
        required_cols = {"high", "low", "close"}
        if not required_cols.issubset(df.columns):
            raise ValueError(f"Missing required columns: {sorted(required_cols - set(df.columns))}")

        atr = self.compute_atr(df)
        mults = self.generate_multiplier_grid()

        all_trend: dict[float, pd.Series] = {}
        all_band: dict[float, pd.Series] = {}
        all_score: dict[float, pd.Series] = {}

        # Evaluate all multipliers
        for m in mults:
            tdir, band = self.supertrend_for_multiplier(df, atr, m)
            score = self.performance_score(df["close"], tdir)
            all_trend[m] = tdir
            all_band[m] = band
            all_score[m] = score

        # Select best multiplier at each timepoint
        score_df = pd.DataFrame(all_score)
        best_mult = score_df.idxmax(axis=1)
        # Handle early periods where scores are NaN by defaulting to min_mult
        best_mult = best_mult.fillna(float(self.config.min_mult))

        # Extract chosen trend and band
        idx = df.index
        chosen_trend = pd.Series(index=idx, dtype=int)
        chosen_band = pd.Series(index=idx, dtype=float)

        for i in idx:
            m = best_mult.loc[i]
            chosen_trend.loc[i] = int(all_trend[m].loc[i])
            chosen_band.loc[i] = float(all_band[m].loc[i])

        # Create feature DataFrame
        features = pd.DataFrame(
            {
                "st_atr": atr.values,
                "st_best_multiplier": best_mult.values,
                "st_trend_dir": chosen_trend.values,
                "st_band": chosen_band.values,
            },
            index=df.index,
        )

        # Signals
        prev_trend = features["st_trend_dir"].shift(1).fillna(0)
        features["st_long_entry"] = (
            (features["st_trend_dir"] == 1) & (prev_trend <= 0)
        ).astype(int)
        features["st_short_entry"] = (
            (features["st_trend_dir"] == -1) & (prev_trend >= 0)
        ).astype(int)

        # Distance from band
        features["st_price_distance"] = (df["close"] - features["st_band"]) / features["st_band"] * 100

        # Trend strength (how long in same direction)
        trend_changes = features["st_trend_dir"].ne(features["st_trend_dir"].shift(1))
        trend_groups = trend_changes.cumsum()
        features["st_trend_strength"] = trend_groups.groupby(trend_groups).cumcount()

        return features


