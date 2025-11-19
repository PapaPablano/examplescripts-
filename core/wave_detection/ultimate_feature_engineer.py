"""
Ultimate Feature Engineer

Combines legacy ML features with adaptive SuperTrend AI
"""

from __future__ import annotations
from typing import Dict
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
from .supertrend_ai import AdaptiveSuperTrend, SuperTrendConfig


class UltimateFeatureEngineer:
    """
    39-feature engineering pipeline combining:
    - Legacy ML features (31)
    - Adaptive SuperTrend AI (8)
    Total: 39 features
    """

    def __init__(
        self, config: Dict | None = None, enable_nan_report: bool = False
    ) -> None:
        self.config = config or {
            "rsi_period": 14,
            "macd_fast": 12,
            "macd_slow": 26,
            "macd_signal": 9,
            "bollinger_period": 20,
            "bollinger_std": 2,
            "kdj_period": 9,
            "k_smooth": 3,
            "d_smooth": 3,
        }

        # Initialize SuperTrend AI
        self.supertrend = AdaptiveSuperTrend(
            SuperTrendConfig(
                length=10,
                min_mult=1,
                max_mult=6,
                step=0.5,
                perf_alpha=0.94,
                window=200,
            )
        )
        self.enable_nan_report = enable_nan_report  # Flag to toggle NaN reporting

    def create_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Create complete 39-feature set.
        """
        required = {"open", "high", "low", "close", "volume"}
        if not required.issubset(df.columns):
            missing = sorted(required - set(df.columns))
            raise ValueError(f"Missing required columns: {missing}")

        features = pd.DataFrame(index=df.index)

        # 1. Basic OHLC (5)
        features["open"] = df["open"]
        features["high"] = df["high"]
        features["low"] = df["low"]
        features["close"] = df["close"]
        features["volume"] = df["volume"]

        # 2. Lag Features (4) -> lags 1..4
        for lag in [1, 2, 3, 4]:
            features[f"close_lag_{lag}"] = df["close"].shift(lag)

        # 3. Return Features (3) -> periods 1, 3, 5
        for period in [1, 3, 5]:
            features[f"close_return_{period}"] = df["close"].pct_change(period)

        # 4. Adaptive SuperTrend AI (8)
        st_features = self.supertrend.compute_features(df)
        for col in st_features.columns:
            features[col] = st_features[col]

        # 5. Standard Deviations (3) -> windows 10, 20, 50
        for window in [10, 20, 50]:
            features[f"close_std_{window}"] = df["close"].rolling(window).std()

        # 6. Volume MAs (3) -> windows 10, 20, 50
        for window in [10, 20, 50]:
            features[f"volume_ma_{window}"] = df["volume"].rolling(window).mean()

        # 7. RSI (1)
        features["close_rsi_14"] = self._calculate_rsi(df["close"], 14)

        # 8. KDJ/Stochastic (5)
        kdj = self._calculate_kdj(df)
        features["close_kdj_k"] = kdj["k"]
        features["close_kdj_d"] = kdj["d"]
        features["close_kdj_j"] = kdj["j"]
        features["close_j_minus_d"] = kdj["j"] - kdj["d"]
        features["close_j_position_relative_d"] = (kdj["j"] > kdj["d"]).astype(int)

        # 9. MACD (2)
        macd = self._calculate_macd(df["close"])
        features["close_macd"] = macd["macd"]
        features["close_macd_signal"] = macd["signal"]

        # 10. Bollinger Bands (2)
        bb = self._calculate_bollinger(df["close"])
        features["close_bollinger_upper"] = bb["upper"]
        features["close_bollinger_lower"] = bb["lower"]

        # 11. Price moving averages (3) -> add to reach legacy 31
        for window in [10, 20, 50]:
            features[f"close_ma_{window}"] = df["close"].rolling(window).mean()

        # Run NaN report if enabled (before any cleanup/dropna)
        if self.enable_nan_report:
            self.report_nan_distribution(features)

        return features

    # Backwards-compatible alias for external tests
    def engineer_features(self, df: pd.DataFrame) -> pd.DataFrame:
        return self.create_features(df)

    def report_nan_distribution(
        self, df: pd.DataFrame, columns: list | None = None, save_plot: bool = True
    ) -> pd.DataFrame:
        """
        Analyze and report NaN patterns in features. Integrated for post-creation diagnostics.
        Key columns auto-targeted: rolling MAs, STDs, etc.
        """
        if columns is None:
            # Auto-target common NaN-prone columns (rolling windows, indicators)
            columns = [
                "close_ma_10",
                "close_ma_20",
                "close_ma_50",
                "close_std_10",
                "close_std_20",
                "close_std_50",
                "volume_ma_10",
                "volume_ma_20",
                "volume_ma_50",
                "close_rsi_14",
                "close_macd",
                "close_macd_signal",
            ]

        nan_summary = {}
        total_rows = len(df)
        output_dir = Path("outputs/nan_reports")
        output_dir.mkdir(exist_ok=True, parents=True)

        for col in columns:
            if col in df.columns:
                nan_count = df[col].isna().sum()
                nan_percentage = nan_count / total_rows * 100 if total_rows > 0 else 0
                first_valid_idx = df[col].first_valid_index()
                nan_summary[col] = {
                    "NaN Count": nan_count,
                    "NaN %": f"{nan_percentage:.2f}%",
                    "First Valid Row": (
                        first_valid_idx if first_valid_idx is not None else "All NaN"
                    ),
                }

        if not nan_summary:
            print("✅ No NaN-prone columns found or all clean.")
            return pd.DataFrame()

        report_df = pd.DataFrame.from_dict(nan_summary, orient="index")
        print("=== NaN Distribution Report (Post-Feature Creation) ===")
        print(report_df)

        # Save report as CSV for review
        timestamp = pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")
        report_path = output_dir / f"nan_summary_{timestamp}.csv"
        report_df.to_csv(report_path)
        print(f"📊 Report saved: {report_path}")

        # Visualize if enabled
        if save_plot:
            plt.figure(figsize=(12, len(report_df) * 0.4 + 2))
            valid_cols = [col for col in report_df.index if col in df.columns]
            if valid_cols:
                sns.heatmap(
                    df[valid_cols].isna().transpose(),
                    cmap="coolwarm",
                    cbar_kws={"label": "NaN (1=Missing)"},
                    linewidths=0.2,
                )
                plt.title(f"NaN Heatmap - {len(df)} Rows, Focus on Rolling Features")
                plt.xlabel("Row Index")
                plt.ylabel("Features")
                plot_path = output_dir / f"nan_heatmap_{timestamp}.png"
                plt.savefig(plot_path, dpi=150, bbox_inches="tight")
                plt.close()
                print(f"📈 Heatmap saved: {plot_path}")

        return report_df

    def _calculate_rsi(self, close: pd.Series, period: int) -> pd.Series:
        """Calculate RSI indicator."""
        delta = close.diff().astype(float)
        gain = (delta.where(delta > 0, 0.0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0.0)).rolling(window=period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi

    def _calculate_kdj(self, df: pd.DataFrame) -> Dict[str, pd.Series]:
        """Calculate KDJ/Stochastic indicators."""
        period = self.config["kdj_period"]
        k_smooth = self.config["k_smooth"]
        d_smooth = self.config["d_smooth"]
        low_min = df["low"].rolling(window=period).min()
        high_max = df["high"].rolling(window=period).max()
        rsv = 100 * ((df["close"] - low_min) / (high_max - low_min))
        k = rsv.ewm(span=k_smooth, adjust=False).mean()
        d = k.ewm(span=d_smooth, adjust=False).mean()
        j = 3 * k - 2 * d
        return {"k": k, "d": d, "j": j}

    def _calculate_macd(self, close: pd.Series) -> Dict[str, pd.Series]:
        """Calculate MACD indicator."""
        fast = self.config["macd_fast"]
        slow = self.config["macd_slow"]
        signal = self.config["macd_signal"]
        ema_fast = close.ewm(span=fast, adjust=False).mean()
        ema_slow = close.ewm(span=slow, adjust=False).mean()
        macd = ema_fast - ema_slow
        macd_signal = macd.ewm(span=signal, adjust=False).mean()
        return {"macd": macd, "signal": macd_signal}

    def _calculate_bollinger(self, close: pd.Series) -> Dict[str, pd.Series]:
        """Calculate Bollinger Bands."""
        period = self.config["bollinger_period"]
        std_mult = self.config["bollinger_std"]
        sma = close.rolling(window=period).mean()
        std = close.rolling(window=period).std()
        upper = sma + (std * std_mult)
        lower = sma - (std * std_mult)
        return {"upper": upper, "lower": lower}
