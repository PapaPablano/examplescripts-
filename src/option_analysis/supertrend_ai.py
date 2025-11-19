"""SuperTrend AI indicator with K-means clustering for adaptive trend detection.

This implementation uses machine learning to optimize SuperTrend parameters
by clustering historical performance and selecting the best-performing factor.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
import warnings

warnings.filterwarnings('ignore')


class SuperTrendAI:
    """
    AI-enhanced SuperTrend indicator using K-means clustering.
    
    Analyzes historical performance of multiple SuperTrend factors and uses
    K-means clustering to adaptively select the optimal factor based on
    recent market conditions.
    """
    
    def __init__(
        self,
        df: pd.DataFrame,
        atr_length: int = 10,
        min_mult: float = 1.0,
        max_mult: float = 5.0,
        step: float = 0.5,
        perf_alpha: float = 10.0,
        from_cluster: str = 'Best',
        max_iter: int = 1000,
        max_data: int = 10000,
    ):
        """
        Initialize SuperTrend AI indicator.
        
        Args:
            df: DataFrame with OHLC columns ['open', 'high', 'low', 'close']
            atr_length: ATR calculation period (default 10)
            min_mult: Minimum ATR multiplier factor (default 1.0)
            max_mult: Maximum ATR multiplier factor (default 5.0)
            step: Step size between factors (default 0.5)
            perf_alpha: Performance memory parameter (default 10.0)
            from_cluster: Cluster selection - 'Best', 'Average', or 'Worst'
            max_iter: Maximum K-means iterations (default 1000)
            max_data: Maximum historical bars to consider (default 10000)
        
        Raises:
            ValueError: If required columns missing or invalid parameters
        """
        required = {'open', 'high', 'low', 'close'}
        if not required.issubset(df.columns):
            missing = required - set(df.columns)
            raise ValueError(f"DataFrame missing required columns: {missing}")
        
        if min_mult > max_mult:
            raise ValueError(f'Minimum factor ({min_mult}) > maximum factor ({max_mult})')
        
        if from_cluster not in ['Best', 'Average', 'Worst']:
            raise ValueError(f"from_cluster must be 'Best', 'Average', or 'Worst'")
        
        self.df = df.copy()
        self.atr_length = atr_length
        self.min_mult = min_mult
        self.max_mult = max_mult
        self.step = step
        self.perf_alpha = perf_alpha
        self.from_cluster = from_cluster
        self.max_iter = max_iter
        self.max_data = max_data
        
        # Generate factor array
        self.factors = np.arange(min_mult, max_mult + step, step)
    
    def calculate_atr(self) -> pd.Series:
        """Calculate Average True Range using EMA."""
        high = self.df['high']
        low = self.df['low']
        close = self.df['close']
        
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.ewm(span=self.atr_length, adjust=False).mean()
        
        return atr
    
    def calculate_supertrend(
        self,
        atr: pd.Series,
        factor: float,
    ) -> tuple[pd.Series, pd.Series, pd.Series, pd.Series]:
        """
        Calculate SuperTrend for a given ATR multiplier factor.
        
        Args:
            atr: Average True Range series
            factor: ATR multiplier
        
        Returns:
            Tuple of (supertrend, trend, final_upper, final_lower)
        """
        high = self.df['high']
        low = self.df['low']
        close = self.df['close']
        
        hl2 = (high + low) / 2
        
        # Basic bands
        upper_band = hl2 + (atr * factor)
        lower_band = hl2 - (atr * factor)
        
        # Final bands (with trailing logic)
        final_upper = pd.Series(0.0, index=self.df.index)
        final_lower = pd.Series(0.0, index=self.df.index)
        supertrend = pd.Series(0.0, index=self.df.index)
        trend = pd.Series(0, index=self.df.index)
        
        # Initialize first bar (matches original reference - no special initialization)
        final_upper.iloc[0] = upper_band.iloc[0]
        final_lower.iloc[0] = lower_band.iloc[0]
        trend.iloc[0] = 0  # Start with neutral trend (original behavior)
        supertrend.iloc[0] = final_upper.iloc[0]  # Default to upper band
        
        for i in range(1, len(self.df)):
            # Final upper band (trail down)
            if (upper_band.iloc[i] < final_upper.iloc[i-1]) or \
               (close.iloc[i-1] > final_upper.iloc[i-1]):
                final_upper.iloc[i] = upper_band.iloc[i]
            else:
                final_upper.iloc[i] = final_upper.iloc[i-1]
            
            # Final lower band (trail up)
            if (lower_band.iloc[i] > final_lower.iloc[i-1]) or \
               (close.iloc[i-1] < final_lower.iloc[i-1]):
                final_lower.iloc[i] = lower_band.iloc[i]
            else:
                final_lower.iloc[i] = final_lower.iloc[i-1]
            
            # Trend determination (CORRECT LOGIC - matches original reference)
            # When price breaks ABOVE upper band = Bullish (broke resistance)
            # When price breaks BELOW lower band = Bearish (broke support)
            if close.iloc[i] > final_upper.iloc[i]:
                trend.iloc[i] = 1  # Bullish - price broke above resistance
            elif close.iloc[i] < final_lower.iloc[i]:
                trend.iloc[i] = -1  # Bearish - price broke below support
            else:
                trend.iloc[i] = trend.iloc[i-1]  # Continue previous trend
            
            # SuperTrend output (trailing stop)
            if trend.iloc[i] == 1:
                supertrend.iloc[i] = final_lower.iloc[i]
            else:
                supertrend.iloc[i] = final_upper.iloc[i]
        
        return supertrend, trend, final_upper, final_lower
    
    def calculate_performance(
        self,
        supertrend: pd.Series,
        trend: pd.Series,
    ) -> float:
        """
        Calculate performance metric for a SuperTrend configuration.
        
        Measures how well the SuperTrend captured price movements using
        exponential smoothing. Follows LuxAlgo formula:
        P(t, factor) = P(t-1, factor) + α × (ΔC(t) × S(t-1, factor) - P(t-1, factor))
        
        where α ∈ (0, 1) is the performance memory parameter (direct alpha value).
        
        Args:
            supertrend: SuperTrend series
            trend: Trend direction series (-1=bearish, 1=bullish)
        
        Returns:
            Final performance value
        """
        close = self.df['close']
        perf = pd.Series(0.0, index=self.df.index)
        
        # LuxAlgo uses perf_alpha directly as α ∈ (0, 1)
        # For backward compatibility with default value 10.0, convert to proper alpha
        # If perf_alpha > 1, treat as EMA span and convert: alpha = 2/(span+1)
        # If perf_alpha <= 1, use directly as alpha
        if self.perf_alpha > 1.0:
            # Legacy mode: treat as EMA span
            alpha = min(2 / (self.perf_alpha + 1), 0.99)
        else:
            # Direct alpha mode (LuxAlgo standard)
            alpha = min(max(self.perf_alpha, 0.01), 0.99)
        
        for i in range(1, len(self.df)):
            # S(t-1, factor) = sign(close[t-1] - supertrend[t-1])
            # ΔC(t) = close[t] - close[t-1]
            # Signal strength based on price position relative to SuperTrend
            signal = np.sign(close.iloc[i-1] - supertrend.iloc[i-1])
            price_change = close.iloc[i] - close.iloc[i-1]
            
            # Update performance with exponential smoothing
            # Rewards correct direction, penalizes wrong direction
            perf.iloc[i] = perf.iloc[i-1] + alpha * (price_change * signal - perf.iloc[i-1])
        
        return perf.iloc[-1]
    
    def run_kmeans_clustering(
        self,
        performances: list[float],
        factors: list[float],
    ) -> tuple[float, dict, dict, dict]:
        """
        Perform K-means clustering on performance data.
        
        Clusters SuperTrend factors by performance into Best/Average/Worst groups.
        
        Args:
            performances: List of performance values for each factor
            factors: List of factor values tested
        
        Returns:
            Tuple of (target_factor, clusters, perf_clusters, cluster_mapping)
        """
        # Use recent data only
        data_limit = min(len(performances), self.max_data)
        perf_array = np.array(performances[-data_limit:]).reshape(-1, 1)
        factor_array = np.array(factors[-data_limit:])
        
        # Handle edge case: insufficient factors for 3-cluster clustering
        if len(perf_array) < 3:
            # Not enough factors - just pick the best one based on performance
            best_idx = np.argmax(perf_array.flatten())
            optimal_factor = factor_array[best_idx]
            
            # Create dummy clusters
            clusters = {0: [], 1: [], 2: []}
            perf_clusters = {0: [], 1: [], 2: []}
            cluster_mapping = {0: 'Average', 1: 'Average', 2: 'Average'}
            
            # Assign all to cluster 0
            clusters[0] = factor_array.tolist()
            perf_clusters[0] = perf_array.flatten().tolist()
            
            return optimal_factor, clusters, perf_clusters, cluster_mapping
        
        # Initialize centroids using quartiles for better convergence
        q25 = np.percentile(perf_array, 25)
        q50 = np.percentile(perf_array, 50)
        q75 = np.percentile(perf_array, 75)
        
        initial_centroids = np.array([[q25], [q50], [q75]])
        
        # Perform K-means clustering
        kmeans = KMeans(
            n_clusters=3,
            init=initial_centroids,
            max_iter=self.max_iter,
            n_init=1,
            random_state=42,
        )
        labels = kmeans.fit_predict(perf_array)
        
        # Group factors by cluster
        clusters = {0: [], 1: [], 2: []}
        perf_clusters = {0: [], 1: [], 2: []}
        
        for i, label in enumerate(labels):
            clusters[label].append(factor_array[i])
            perf_clusters[label].append(perf_array[i][0])
        
        # Sort clusters by average performance
        cluster_means = {
            k: np.mean(v) if len(v) > 0 else 0
            for k, v in perf_clusters.items()
        }
        sorted_clusters = sorted(cluster_means.items(), key=lambda x: x[1])
        
        # Map to worst, average, best
        cluster_mapping = {
            sorted_clusters[0][0]: 'Worst',
            sorted_clusters[1][0]: 'Average',
            sorted_clusters[2][0]: 'Best',
        }
        
        # Get target cluster factors
        target_label = [k for k, v in cluster_mapping.items() 
                       if v == self.from_cluster][0]
        target_factors = clusters[target_label]
        
        # Return mean of best factors or fallback to min_mult
        optimal_factor = np.mean(target_factors) if target_factors else self.min_mult
        
        return optimal_factor, clusters, perf_clusters, cluster_mapping
    
    def calculate_cluster_dispersion(self, clusters: dict, perf_clusters: dict) -> dict:
        """
        Calculate centroid dispersion for each cluster.
        
        Args:
            clusters: Dictionary mapping cluster_id to list of factors
            perf_clusters: Dictionary mapping cluster_id to list of performance values
        
        Returns:
            Dictionary mapping cluster_id to dispersion value
        """
        dispersions = {}
        for cluster_id, factors in clusters.items():
            if len(factors) > 1:
                # Calculate standard deviation of factors within cluster
                dispersions[cluster_id] = float(np.std(factors))
            else:
                # Single factor cluster has zero dispersion
                dispersions[cluster_id] = 0.0
        return dispersions
    
    def get_signal_performance_metrics(self, result_df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate performance metrics for each signal.
        
        Args:
            result_df: DataFrame with SuperTrend AI results
        
        Returns:
            DataFrame with signal performance metrics
        """
        signals = result_df[result_df['signal'] != 0].copy()
        
        if len(signals) == 0:
            return pd.DataFrame()
        
        # Calculate performance at each signal
        signal_metrics = []
        for idx, row in signals.iterrows():
            # Get performance index at signal time
            perf_idx = result_df.loc[idx, 'perf_ama'] if 'perf_ama' in result_df.columns else 0
            
            # Calculate distance from SuperTrend
            distance = row['close'] - row['supertrend']
            distance_pct = (distance / row['close']) * 100
            
            # Get ATR factor used
            factor = row.get('target_factor', 0)
            
            signal_metrics.append({
                'timestamp': row.get('timestamp', idx),
                'signal_type': 'Buy' if row['signal'] == 1 else 'Sell',
                'price': row['close'],
                'supertrend_level': row['supertrend'],
                'distance': distance,
                'distance_pct': distance_pct,
                'atr_factor': factor,
                'performance_index': perf_idx,
                'trend': 'Bullish' if row['trend'] == 1 else 'Bearish'
            })
        
        return pd.DataFrame(signal_metrics)
    
    def get_cluster_diagnostics(self, clusters: dict, perf_clusters: dict, 
                               cluster_mapping: dict) -> dict:
        """
        Get comprehensive cluster diagnostics for dashboard display.
        
        Args:
            clusters: Dictionary mapping cluster_id to list of factors
            perf_clusters: Dictionary mapping cluster_id to list of performance values
            cluster_mapping: Dictionary mapping cluster_id to cluster name
        
        Returns:
            Dictionary with cluster diagnostics
        """
        dispersions = self.calculate_cluster_dispersion(clusters, perf_clusters)
        
        diagnostics = {}
        for cluster_id, cluster_name in cluster_mapping.items():
            factors = clusters.get(cluster_id, [])
            performances = perf_clusters.get(cluster_id, [])
            
            diagnostics[cluster_name] = {
                'size': len(factors),
                'dispersion': dispersions.get(cluster_id, 0.0),
                'factors': factors,
                'avg_performance': np.mean(performances) if performances else 0.0,
                'min_performance': np.min(performances) if performances else 0.0,
                'max_performance': np.max(performances) if performances else 0.0,
            }
        
        return diagnostics
    
    def calculate(self) -> tuple[pd.DataFrame, dict]:
        """
        Main calculation method - runs full SuperTrend AI analysis.
        
        Returns:
            Tuple of (result_df, info_dict) where:
                - result_df has columns: supertrend, trend, perf_ama, target_factor, signal
                - info_dict contains clustering metadata
        """
        atr = self.calculate_atr()
        
        # Calculate SuperTrend for all factors
        all_supertrends = []
        all_performances = []
        
        for factor in self.factors:
            st, trend, _, _ = self.calculate_supertrend(atr, factor)
            perf = self.calculate_performance(st, trend)
            all_supertrends.append(st)
            all_performances.append(perf)
        
        # Perform clustering to find optimal factor
        target_factor, clusters, perf_clusters, cluster_map = \
            self.run_kmeans_clustering(all_performances, self.factors.tolist())
        
        # Calculate final SuperTrend with optimal factor
        final_st, final_trend, final_upper, final_lower = \
            self.calculate_supertrend(atr, target_factor)
        
        # Calculate performance index
        close = self.df['close']
        # Use a reasonable span for the denominator calculation (not perf_alpha)
        den = close.diff().abs().ewm(span=10, adjust=False).mean()
        
        cluster_perf_values = [
            v for k, v in perf_clusters.items()
            if cluster_map.get(k) == self.from_cluster
        ]
        cluster_perf = np.mean(cluster_perf_values) if cluster_perf_values else 0
        perf_idx = max(cluster_perf, 0) / (den.iloc[-1] + 1e-10)
        
        # Adaptive MA calculation (smoothed SuperTrend)
        perf_ama = pd.Series(final_st.iloc[0], index=self.df.index)
        for i in range(1, len(self.df)):
            perf_ama.iloc[i] = perf_ama.iloc[i-1] + \
                              perf_idx * (final_st.iloc[i] - perf_ama.iloc[i-1])
        
        # Store results
        self.df['supertrend'] = final_st
        self.df['trend'] = final_trend
        self.df['perf_ama'] = perf_ama
        self.df['target_factor'] = target_factor
        self.df['upper_band'] = final_upper
        self.df['lower_band'] = final_lower
        
        # Generate trading signals (updated for -1/1 convention)
        self.df['signal'] = 0
        for i in range(1, len(self.df)):
            if self.df['trend'].iloc[i-1] == -1 and self.df['trend'].iloc[i] == 1:
                self.df.loc[self.df.index[i], 'signal'] = 1  # Buy signal (bearish to bullish)
            elif self.df['trend'].iloc[i-1] == 1 and self.df['trend'].iloc[i] == -1:
                self.df.loc[self.df.index[i], 'signal'] = -1  # Sell signal (bullish to bearish)
        
        # Calculate cluster diagnostics
        cluster_diagnostics = self.get_cluster_diagnostics(clusters, perf_clusters, cluster_map)
        
        # Calculate signal performance metrics
        signal_metrics = self.get_signal_performance_metrics(self.df)
        
        info = {
            'target_factor': target_factor,
            'clusters': clusters,
            'perf_clusters': perf_clusters,
            'cluster_mapping': cluster_map,
            'performance_index': perf_idx,
            'cluster_diagnostics': cluster_diagnostics,
            'signal_metrics': signal_metrics,
            'cluster_dispersions': self.calculate_cluster_dispersion(clusters, perf_clusters),
        }
        
        return self.df, info


def calculate_supertrend_ai_features(
    df: pd.DataFrame,
    atr_length: int = 10,
    min_mult: float = 1.0,
    max_mult: float = 5.0,
    step: float = 0.5,
    perf_alpha: float = 10.0,
    from_cluster: str = 'Best',
) -> pd.DataFrame:
    """
    Convenience function to calculate SuperTrend AI features.
    
    Args:
        df: DataFrame with OHLC data
        atr_length: ATR period
        min_mult: Minimum ATR multiplier
        max_mult: Maximum ATR multiplier
        step: Step between factors
        perf_alpha: Performance smoothing
        from_cluster: 'Best', 'Average', or 'Worst'
    
    Returns:
        DataFrame with SuperTrend AI features:
            - supertrend_ai: Trailing stop level
            - supertrend_ai_trend: Trend direction (0=bearish, 1=bullish)
            - supertrend_ai_ama: Adaptive MA (smoothed trailing stop)
            - supertrend_ai_signal: Trading signal (1=buy, -1=sell, 0=hold)
            - supertrend_ai_distance: Distance from price to trailing stop
    """
    st_ai = SuperTrendAI(
        df=df,
        atr_length=atr_length,
        min_mult=min_mult,
        max_mult=max_mult,
        step=step,
        perf_alpha=perf_alpha,
        from_cluster=from_cluster,
    )
    
    result_df, info = st_ai.calculate()
    
    # Extract relevant features with clear naming
    features = pd.DataFrame(index=df.index)
    features['supertrend_ai'] = result_df['supertrend']
    features['supertrend_ai_trend'] = result_df['trend']
    features['supertrend_ai_ama'] = result_df['perf_ama']
    features['supertrend_ai_signal'] = result_df['signal']
    
    # Additional derived features
    features['supertrend_ai_distance'] = df['close'] - result_df['supertrend']
    features['supertrend_ai_upper'] = result_df['upper_band']
    features['supertrend_ai_lower'] = result_df['lower_band']
    
    return features
