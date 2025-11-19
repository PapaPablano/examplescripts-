#!/usr/bin/env python3
"""
Regime-Adaptive Trading System

Detects market regimes and uses appropriate parameters:
- Trending Regime: Optimized parameters (for Folds 6-7 performance)
- Ranging Regime: Conservative parameters (for stability)

This addresses the core issue: system doesn't adapt to changing market conditions.
"""

import pandas as pd
import numpy as np
from typing import Dict, Tuple, Optional
import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class RegimeParameters:
    """Parameters optimized for specific market regimes."""
    name: str
    max_depth: int
    learning_rate: float
    n_estimators: int
    subsample: float
    colsample_bytree: float
    min_child_weight: int
    gamma: float
    reg_alpha: float
    reg_lambda: float
    objective: str = 'binary:logistic'
    eval_metric: str = 'logloss'
    random_state: int = 42

class RegimeDetector:
    """
    Detects market regime based on volatility and trend strength.
    
    Regime Types:
    - TRENDING: High volatility + strong trend (use optimized params)
    - RANGING: Low volatility + weak trend (use conservative params)
    - TRANSITION: Mixed signals (use balanced params)
    """
    
    def __init__(self, 
                 volatility_window: int = 20,
                 trend_window: int = 50,
                 volatility_threshold: float = 0.02,
                 trend_threshold: float = 0.1):
        """
        Initialize regime detector.
        
        Args:
            volatility_window: Window for volatility calculation
            trend_window: Window for trend strength calculation
            volatility_threshold: Minimum volatility for trending regime
            trend_threshold: Minimum trend strength for trending regime
        """
        self.volatility_window = volatility_window
        self.trend_window = trend_window
        self.volatility_threshold = volatility_threshold
        self.trend_threshold = trend_threshold
        
    def calculate_volatility(self, prices: pd.Series) -> float:
        """Calculate rolling volatility (standard deviation of returns)."""
        returns = prices.pct_change().dropna()
        return returns.rolling(self.volatility_window).std().iloc[-1]
    
    def calculate_trend_strength(self, prices: pd.Series) -> float:
        """Calculate trend strength using linear regression slope."""
        if len(prices) < self.trend_window:
            return 0.0
            
        recent_prices = prices.tail(self.trend_window)
        x = np.arange(len(recent_prices))
        y = recent_prices.values
        
        # Linear regression
        slope = np.polyfit(x, y, 1)[0]
        
        # Normalize by price level
        trend_strength = abs(slope) / recent_prices.mean()
        return trend_strength
    
    def detect_regime(self, df_4hr: pd.DataFrame) -> str:
        """
        Detect current market regime.
        
        Returns:
            'TRENDING': High volatility + strong trend
            'RANGING': Low volatility + weak trend  
            'TRANSITION': Mixed signals
        """
        if len(df_4hr) < max(self.volatility_window, self.trend_window):
            return 'TRANSITION'
            
        close_prices = df_4hr['close']
        
        # Calculate regime indicators
        volatility = self.calculate_volatility(close_prices)
        trend_strength = self.calculate_trend_strength(close_prices)
        
        logger.info(f"Regime Detection - Volatility: {volatility:.4f}, Trend: {trend_strength:.4f}")
        
        # Regime classification
        if volatility > self.volatility_threshold and trend_strength > self.trend_threshold:
            return 'TRENDING'
        elif volatility < self.volatility_threshold * 0.7 and trend_strength < self.trend_threshold * 0.7:
            return 'RANGING'
        else:
            return 'TRANSITION'

class RegimeAdaptiveSystem:
    """
    Regime-adaptive trading system that switches parameters based on market conditions.
    """
    
    def __init__(self):
        """Initialize with regime-specific parameter sets."""
        
        # TRENDING REGIME: Optimized parameters (from your tuning)
        # These achieved 62.5% in Folds 6-7 (trending periods)
        self.trending_params = RegimeParameters(
            name="TRENDING",
            max_depth=5,
            learning_rate=0.05722254612428182,
            n_estimators=150,
            subsample=0.6035430083038171,
            colsample_bytree=0.8418785406442618,
            min_child_weight=1,
            gamma=0.28280528860346865,
            reg_alpha=0.5902001512530208,
            reg_lambda=0.5269645149110974
        )
        
        # RANGING REGIME: Conservative parameters (for stability)
        # These should perform better in sideways markets
        self.ranging_params = RegimeParameters(
            name="RANGING",
            max_depth=3,  # Shallower trees
            learning_rate=0.01,  # Lower learning rate
            n_estimators=200,  # More trees
            subsample=0.8,  # More conservative sampling
            colsample_bytree=0.9,  # Use more features
            min_child_weight=5,  # More conservative splits
            gamma=0.5,  # Higher regularization
            reg_alpha=1.0,  # Higher L1 regularization
            reg_lambda=2.0  # Higher L2 regularization
        )
        
        # TRANSITION REGIME: Balanced parameters
        self.transition_params = RegimeParameters(
            name="TRANSITION",
            max_depth=4,
            learning_rate=0.03,
            n_estimators=175,
            subsample=0.7,
            colsample_bytree=0.8,
            min_child_weight=3,
            gamma=0.3,
            reg_alpha=0.5,
            reg_lambda=1.0
        )
        
        # Initialize regime detector
        self.regime_detector = RegimeDetector()
        
        # Track regime history
        self.regime_history = []
        
    def get_regime_parameters(self, regime: str) -> RegimeParameters:
        """Get parameters for specific regime."""
        if regime == 'TRENDING':
            return self.trending_params
        elif regime == 'RANGING':
            return self.ranging_params
        else:  # TRANSITION
            return self.transition_params
    
    def detect_and_get_parameters(self, df_4hr: pd.DataFrame) -> Tuple[str, RegimeParameters]:
        """
        Detect regime and return appropriate parameters.
        
        Returns:
            (regime_name, parameters)
        """
        regime = self.regime_detector.detect_regime(df_4hr)
        parameters = self.get_regime_parameters(regime)
        
        # Track regime history
        self.regime_history.append({
            'timestamp': df_4hr.index[-1],
            'regime': regime,
            'volatility': self.regime_detector.calculate_volatility(df_4hr['close']),
            'trend_strength': self.regime_detector.calculate_trend_strength(df_4hr['close'])
        })
        
        logger.info(f"Detected regime: {regime}")
        logger.info(f"Using parameters: {parameters.name}")
        
        return regime, parameters
    
    def get_regime_stats(self) -> Dict:
        """Get statistics about regime detection."""
        if not self.regime_history:
            return {}
            
        df_history = pd.DataFrame(self.regime_history)
        
        regime_counts = df_history['regime'].value_counts()
        total_periods = len(df_history)
        
        stats = {
            'total_periods': total_periods,
            'regime_distribution': regime_counts.to_dict(),
            'regime_percentages': (regime_counts / total_periods * 100).to_dict(),
            'avg_volatility': df_history['volatility'].mean(),
            'avg_trend_strength': df_history['trend_strength'].mean()
        }
        
        return stats

def create_regime_adaptive_ensemble():
    """
    Create a regime-adaptive version of CustomTradingEnsemble.
    
    This will be imported and used in the validation script.
    """
    from custom_trading_ensemble import CustomTradingEnsemble
    
    class RegimeAdaptiveEnsemble(CustomTradingEnsemble):
        """
        Regime-adaptive version of CustomTradingEnsemble.
        
        Automatically detects market regime and uses appropriate parameters.
        """
        
        def __init__(self, regime_system: Optional[RegimeAdaptiveSystem] = None):
            """
            Initialize with regime-adaptive system.
            
            Args:
                regime_system: RegimeAdaptiveSystem instance (creates new if None)
            """
            super().__init__()
            self.regime_system = regime_system or RegimeAdaptiveSystem()
            self.current_regime = None
            self.regime_parameters = None
            
        def train(self, df_10min, df_1hr, df_4hr, df_daily, df_weekly):
            """
            Train with regime-adaptive parameters.
            """
            # Detect regime and get parameters
            self.current_regime, self.regime_parameters = self.regime_system.detect_and_get_parameters(df_4hr)
            
            # Update XGBoost parameters
            self.xgb_params = {
                'objective': self.regime_parameters.objective,
                'eval_metric': self.regime_parameters.eval_metric,
                'max_depth': self.regime_parameters.max_depth,
                'learning_rate': self.regime_parameters.learning_rate,
                'n_estimators': self.regime_parameters.n_estimators,
                'subsample': self.regime_parameters.subsample,
                'colsample_bytree': self.regime_parameters.colsample_bytree,
                'min_child_weight': self.regime_parameters.min_child_weight,
                'gamma': self.regime_parameters.gamma,
                'reg_alpha': self.regime_parameters.reg_alpha,
                'reg_lambda': self.regime_parameters.reg_lambda,
                'random_state': self.regime_parameters.random_state
            }
            
            logger.info(f"Training with {self.current_regime} regime parameters:")
            logger.info(f"  max_depth: {self.regime_parameters.max_depth}")
            logger.info(f"  learning_rate: {self.regime_parameters.learning_rate}")
            logger.info(f"  n_estimators: {self.regime_parameters.n_estimators}")
            
            # Call parent training method
            return super().train(df_10min, df_1hr, df_4hr, df_daily, df_weekly)
        
        def get_regime_info(self) -> Dict:
            """Get current regime information."""
            return {
                'current_regime': self.current_regime,
                'parameters': self.regime_parameters.name if self.regime_parameters else None,
                'regime_stats': self.regime_system.get_regime_stats()
            }
    
    return RegimeAdaptiveEnsemble

if __name__ == "__main__":
    # Test the regime detection
    print("Testing Regime Detection System...")
    
    # Create sample data
    dates = pd.date_range('2023-01-01', periods=100, freq='4H')
    
    # Trending market (high volatility + strong trend)
    trending_prices = 100 + np.cumsum(np.random.normal(0.1, 2, 100))
    trending_df = pd.DataFrame({
        'close': trending_prices,
        'open': trending_prices - 0.5,
        'high': trending_prices + 1,
        'low': trending_prices - 1,
        'volume': np.random.randint(1000, 5000, 100)
    }, index=dates)
    
    # Ranging market (low volatility + weak trend)
    ranging_prices = 100 + np.cumsum(np.random.normal(0.01, 0.5, 100))
    ranging_df = pd.DataFrame({
        'close': ranging_prices,
        'open': ranging_prices - 0.1,
        'high': ranging_prices + 0.2,
        'low': ranging_prices - 0.2,
        'volume': np.random.randint(1000, 2000, 100)
    }, index=dates)
    
    # Test regime detection
    detector = RegimeDetector()
    
    print(f"\nTrending Market Detection:")
    trending_regime = detector.detect_regime(trending_df)
    print(f"  Detected: {trending_regime}")
    
    print(f"\nRanging Market Detection:")
    ranging_regime = detector.detect_regime(ranging_df)
    print(f"  Detected: {ranging_regime}")
    
    # Test regime-adaptive system
    system = RegimeAdaptiveSystem()
    
    print(f"\nRegime-Adaptive System Test:")
    regime, params = system.detect_and_get_parameters(trending_df)
    print(f"  Regime: {regime}")
    print(f"  Parameters: {params.name}")
    print(f"  Learning Rate: {params.learning_rate}")
    print(f"  Max Depth: {params.max_depth}")
    
    print("\n✅ Regime-Adaptive System ready for integration!")

