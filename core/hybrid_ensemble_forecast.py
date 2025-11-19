#!/usr/bin/env python3
"""
Hybrid Ensemble Forecast Script

Combines ML predictions (Wave Analogy/XGBoost) with ARIMA-GARCH forecasts
for superior predictive performance through weighted ensemble.

Usage:
    python hybrid_ensemble_forecast.py \
        --ml-forecast wave_forecast.csv \
        --arima-forecast arima_forecast.csv \
        --symbol TSM --plot

Author: ML Analysis Platform Team
Date: October 28, 2025
"""

import sys
import argparse
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
import logging
import warnings
warnings.filterwarnings('ignore')

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class HybridEnsembleForecaster:
    """
    Hybrid ensemble forecaster combining ML and statistical models.
    Provides agreement-based confidence scoring and enhanced trading signals.
    """
    
    def __init__(self, ml_weight=0.6, arima_weight=0.4, confidence_threshold=0.7):
        """
        Initialize ensemble forecaster.
        
        Args:
            ml_weight: Weight for ML forecast (default: 0.6)
            arima_weight: Weight for ARIMA forecast (default: 0.4)
            confidence_threshold: Threshold for high-confidence signals
        """
        if not np.isclose(ml_weight + arima_weight, 1.0):
            raise ValueError("Weights must sum to 1.0")
        
        self.ml_weight = ml_weight
        self.arima_weight = arima_weight
        self.confidence_threshold = confidence_threshold
        self.symbol = None
        
        logger.info(f"Initialized Hybrid Ensemble")
        logger.info(f"  ML Weight: {ml_weight:.1%}")
        logger.info(f"  ARIMA Weight: {arima_weight:.1%}")
    
    def load_ml_forecast(self, file_path):
        """
        Load ML (Wave Analogy) forecast from CSV.
        
        Args:
            file_path: Path to ML forecast CSV
            
        Returns:
            pandas.DataFrame: ML forecast data
        """
        logger.info(f"Loading ML forecast from {file_path}")
        
        df = pd.read_csv(file_path)
        
        # Handle different column name formats
        columns_lower = {col.lower(): col for col in df.columns}
        
        # Try to find forecast column
        forecast_col = None
        for col_name in ['forecasted_price', 'forecast', 'prediction', 'predicted_price']:
            if col_name in columns_lower:
                forecast_col = columns_lower[col_name]
                break
        
        if forecast_col is None:
            raise ValueError(f"Could not find forecast column in {file_path}")
        
        logger.info(f"Found {len(df)} ML forecast points")
        logger.info(f"Using column: {forecast_col}")
        
        return df
    
    def load_arima_forecast(self, file_path):
        """
        Load ARIMA-GARCH forecast from CSV.
        
        Args:
            file_path: Path to ARIMA forecast CSV
            
        Returns:
            pandas.DataFrame: ARIMA forecast data
        """
        logger.info(f"Loading ARIMA forecast from {file_path}")
        
        df = pd.read_csv(file_path)
        
        logger.info(f"Found {len(df)} ARIMA forecast points")
        
        return df
    
    def align_forecasts(self, ml_df, arima_df):
        """
        Align ML and ARIMA forecasts to same time periods.
        
        Args:
            ml_df: ML forecast dataframe
            arima_df: ARIMA forecast dataframe
            
        Returns:
            tuple: (aligned_ml, aligned_arima)
        """
        logger.info("Aligning forecasts...")
        
        # Use minimum forecast length
        min_len = min(len(ml_df), len(arima_df))
        
        ml_aligned = ml_df.head(min_len).copy()
        arima_aligned = arima_df.head(min_len).copy()
        
        logger.info(f"Using {min_len} forecast periods")
        
        return ml_aligned, arima_aligned
    
    def calculate_agreement_score(self, ml_forecast, arima_forecast):
        """
        Calculate agreement score between ML and ARIMA forecasts.
        
        Args:
            ml_forecast: ML forecast value
            arima_forecast: ARIMA forecast value
            
        Returns:
            float: Agreement score (0-1)
        """
        # Calculate directional agreement
        ml_direction = np.sign(ml_forecast)
        arima_direction = np.sign(arima_forecast)
        
        directional_agreement = 1.0 if ml_direction == arima_direction else 0.0
        
        # Calculate magnitude agreement (inverse of relative difference)
        if ml_forecast != 0 and arima_forecast != 0:
            rel_diff = abs(ml_forecast - arima_forecast) / max(abs(ml_forecast), abs(arima_forecast))
            magnitude_agreement = 1.0 - min(rel_diff, 1.0)
        else:
            magnitude_agreement = 0.5
        
        # Combined agreement (70% directional, 30% magnitude)
        agreement = 0.7 * directional_agreement + 0.3 * magnitude_agreement
        
        return agreement
    
    def generate_ensemble_forecast(self, ml_df, arima_df, symbol='UNKNOWN'):
        """
        Generate hybrid ensemble forecast.
        
        Args:
            ml_df: ML forecast dataframe
            arima_df: ARIMA forecast dataframe
            symbol: Stock symbol
            
        Returns:
            pandas.DataFrame: Ensemble forecast
        """
        self.symbol = symbol
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Generating Hybrid Ensemble Forecast for {symbol}")
        logger.info(f"{'='*60}")
        
        # Align forecasts
        ml_aligned, arima_aligned = self.align_forecasts(ml_df, arima_df)
        
        # Find forecast columns
        ml_cols = {col.lower(): col for col in ml_aligned.columns}
        arima_cols = {col.lower(): col for col in arima_aligned.columns}
        
        # ML forecast column
        ml_forecast_col = None
        for col_name in ['forecasted_price', 'forecast', 'prediction', 'predicted_price']:
            if col_name in ml_cols:
                ml_forecast_col = ml_cols[col_name]
                break
        
        if ml_forecast_col is None:
            ml_forecast_col = ml_aligned.columns[1]  # Fallback to second column
        
        # ARIMA forecast column
        arima_forecast_col = None
        for col_name in ['forecasted_price', 'forecast', 'prediction']:
            if col_name in arima_cols:
                arima_forecast_col = arima_cols[col_name]
                break
        
        if arima_forecast_col is None:
            arima_forecast_col = arima_aligned.columns[1]  # Fallback
        
        # Extract forecasts
        ml_forecasts = ml_aligned[ml_forecast_col].values
        arima_forecasts = arima_aligned[arima_forecast_col].values
        
        # Calculate ensemble forecasts
        ensemble_forecasts = self.ml_weight * ml_forecasts + self.arima_weight * arima_forecasts
        
        # Calculate confidence scores
        confidence_scores = []
        for ml_val, arima_val in zip(ml_forecasts, arima_forecasts):
            agreement = self.calculate_agreement_score(ml_val, arima_val)
            confidence_scores.append(agreement)
        
        confidence_scores = np.array(confidence_scores)
        
        # Generate trading signals
        signals = []
        signal_strengths = []
        position_sizes = []
        
        for i, (ensemble_val, confidence) in enumerate(zip(ensemble_forecasts, confidence_scores)):
            # Get reference price (use first ML or ARIMA value if available)
            if i == 0:
                if 'close' in ml_cols:
                    ref_price = ml_aligned[ml_cols['close']].iloc[0]
                elif 'price' in ml_cols:
                    ref_price = ml_aligned[ml_cols['price']].iloc[0]
                else:
                    ref_price = ml_forecasts[0]  # Use first forecast as reference
            else:
                ref_price = ensemble_forecasts[i-1]
            
            # Calculate price change
            price_change_pct = ((ensemble_val - ref_price) / ref_price) * 100
            
            # Determine signal based on price change and confidence
            if price_change_pct > 2 and confidence > 0.6:
                if confidence > 0.8:
                    signal = 'STRONG BUY'
                    strength = min(price_change_pct / 5, 1.0)
                    position = 1.0
                else:
                    signal = 'BUY'
                    strength = min(price_change_pct / 5, 0.7)
                    position = 0.7
            elif price_change_pct < -2 and confidence > 0.6:
                if confidence > 0.8:
                    signal = 'STRONG SELL'
                    strength = min(abs(price_change_pct) / 5, 1.0)
                    position = -1.0
                else:
                    signal = 'SELL'
                    strength = min(abs(price_change_pct) / 5, 0.7)
                    position = -0.7
            else:
                signal = 'HOLD'
                strength = 0.5
                position = 0.0
            
            signals.append(signal)
            signal_strengths.append(strength * confidence)  # Adjust strength by confidence
            position_sizes.append(position * confidence)  # Risk-adjusted position
        
        # Create results dataframe
        results = pd.DataFrame({
            'date': ml_aligned['date'] if 'date' in ml_cols else range(1, len(ensemble_forecasts)+1),
            'ml_forecast': ml_forecasts,
            'arima_forecast': arima_forecasts,
            'ensemble_forecast': ensemble_forecasts,
            'confidence_score': confidence_scores,
            'signal': signals,
            'signal_strength': signal_strengths,
            'position_size': position_sizes,
            'ml_weight': self.ml_weight,
            'arima_weight': self.arima_weight
        })
        
        results['symbol'] = symbol
        results['forecast_generated'] = datetime.now().isoformat()
        
        # Summary statistics
        logger.info(f"\nEnsemble Forecast Summary:")
        logger.info(f"  Forecast Horizon: {len(results)} periods")
        logger.info(f"  Average Confidence: {confidence_scores.mean():.2%}")
        logger.info(f"  High Confidence Signals: {(confidence_scores > self.confidence_threshold).sum()}")
        logger.info(f"  Signal Distribution:")
        for sig_type in ['STRONG BUY', 'BUY', 'HOLD', 'SELL', 'STRONG SELL']:
            count = (results['signal'] == sig_type).sum()
            if count > 0:
                logger.info(f"    {sig_type}: {count}")
        
        # Model agreement analysis
        ml_arima_corr = np.corrcoef(ml_forecasts, arima_forecasts)[0, 1]
        logger.info(f"  ML-ARIMA Correlation: {ml_arima_corr:.3f}")
        
        return results
    
    def save_forecast(self, forecast_df, output_path=None):
        """
        Save ensemble forecast to CSV.
        
        Args:
            forecast_df: Forecast dataframe
            output_path: Output file path (auto-generated if None)
        """
        if output_path is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_path = f"{self.symbol}_hybrid_ensemble_forecast_{timestamp}.csv"
        
        forecast_df.to_csv(output_path, index=False)
        logger.info(f"\n✓ Ensemble forecast saved to: {output_path}")
        
        return output_path
    
    def plot_forecast(self, forecast_df, save_plot=True):
        """
        Create visualization of ensemble forecast.
        
        Args:
            forecast_df: Forecast dataframe
            save_plot: Whether to save plot to file
        """
        try:
            import matplotlib.pyplot as plt
            import matplotlib.dates as mdates
            
            plt.style.use('seaborn-v0_8-darkgrid')
            fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(14, 12))
            
            x_vals = range(len(forecast_df))
            
            # Plot 1: Forecast comparison
            ax1.plot(x_vals, forecast_df['ml_forecast'], 'b-', linewidth=2, 
                    marker='o', markersize=6, label=f'ML Forecast ({self.ml_weight:.0%})')
            ax1.plot(x_vals, forecast_df['arima_forecast'], 'g-', linewidth=2, 
                    marker='s', markersize=6, label=f'ARIMA Forecast ({self.arima_weight:.0%})')
            ax1.plot(x_vals, forecast_df['ensemble_forecast'], 'r-', linewidth=3, 
                    marker='D', markersize=7, label='Ensemble Forecast', alpha=0.8)
            
            ax1.set_xlabel('Forecast Period', fontsize=12)
            ax1.set_ylabel('Price ($)', fontsize=12)
            ax1.set_title(f'{self.symbol} - Hybrid Ensemble Forecast Comparison', 
                         fontsize=14, fontweight='bold')
            ax1.legend(loc='best', fontsize=10)
            ax1.grid(True, alpha=0.3)
            ax1.set_xticks(x_vals)
            ax1.set_xticklabels([f'P{i+1}' for i in x_vals])
            
            # Plot 2: Confidence scores and signals
            colors = {'STRONG BUY': 'darkgreen', 'BUY': 'lightgreen', 
                     'HOLD': 'gray', 'SELL': 'salmon', 'STRONG SELL': 'darkred'}
            
            bar_colors = [colors.get(sig, 'gray') for sig in forecast_df['signal']]
            
            ax2.bar(x_vals, forecast_df['confidence_score'], alpha=0.7, color=bar_colors,
                   label='Confidence Score')
            ax2.axhline(y=self.confidence_threshold, color='red', linestyle='--', 
                       linewidth=2, label=f'High Confidence Threshold ({self.confidence_threshold:.0%})')
            
            ax2.set_xlabel('Forecast Period', fontsize=12)
            ax2.set_ylabel('Confidence Score', fontsize=12)
            ax2.set_title('Model Agreement & Trading Signals', fontsize=14, fontweight='bold')
            ax2.legend(loc='best', fontsize=10)
            ax2.set_ylim([0, 1.1])
            ax2.grid(True, alpha=0.3, axis='y')
            ax2.set_xticks(x_vals)
            ax2.set_xticklabels([f'P{i+1}' for i in x_vals])
            
            # Add signal labels
            for i, (conf, sig) in enumerate(zip(forecast_df['confidence_score'], forecast_df['signal'])):
                if conf > self.confidence_threshold:
                    ax2.text(i, conf + 0.02, sig, ha='center', va='bottom', 
                            fontsize=8, fontweight='bold', rotation=0)
            
            # Plot 3: Position sizing recommendations
            position_colors = ['darkgreen' if p > 0 else 'darkred' if p < 0 else 'gray' 
                             for p in forecast_df['position_size']]
            
            bars = ax3.bar(x_vals, forecast_df['position_size'], alpha=0.7, color=position_colors)
            ax3.axhline(y=0, color='black', linestyle='-', linewidth=1)
            
            ax3.set_xlabel('Forecast Period', fontsize=12)
            ax3.set_ylabel('Position Size (Risk-Adjusted)', fontsize=12)
            ax3.set_title('Recommended Position Sizing', fontsize=14, fontweight='bold')
            ax3.set_ylim([-1.2, 1.2])
            ax3.grid(True, alpha=0.3, axis='y')
            ax3.set_xticks(x_vals)
            ax3.set_xticklabels([f'P{i+1}' for i in x_vals])
            
            # Add position labels
            for i, (pos, sig) in enumerate(zip(forecast_df['position_size'], forecast_df['signal'])):
                if abs(pos) > 0.5:
                    y_pos = pos + (0.05 if pos > 0 else -0.05)
                    ax3.text(i, y_pos, f'{pos:.2f}', ha='center', va='center', 
                            fontsize=9, fontweight='bold')
            
            plt.tight_layout()
            
            if save_plot:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                plot_path = f"{self.symbol}_hybrid_ensemble_forecast_{timestamp}.png"
                plt.savefig(plot_path, dpi=300, bbox_inches='tight')
                logger.info(f"✓ Plot saved to: {plot_path}")
            
            plt.show()
            
        except ImportError:
            logger.warning("Matplotlib not available. Skipping plot generation.")
        except Exception as e:
            logger.error(f"Error generating plot: {e}")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description='Hybrid Ensemble Forecasting (ML + ARIMA-GARCH)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic ensemble forecast
  python hybrid_ensemble_forecast.py \
      --ml-forecast wave_forecast.csv \
      --arima-forecast arima_forecast.csv \
      --symbol TSM

  # Custom weights (70% ML, 30% ARIMA)
  python hybrid_ensemble_forecast.py \
      --ml-forecast ml_pred.csv \
      --arima-forecast arima_pred.csv \
      --symbol CRWD --weights 0.7,0.3 --plot

  # High confidence threshold
  python hybrid_ensemble_forecast.py \
      --ml-forecast ml.csv --arima-forecast arima.csv \
      --symbol AAPL --confidence 0.8
        """
    )
    
    parser.add_argument('--ml-forecast', required=True, 
                       help='Path to ML forecast CSV file')
    parser.add_argument('--arima-forecast', required=True,
                       help='Path to ARIMA-GARCH forecast CSV file')
    parser.add_argument('--symbol', required=True, help='Stock symbol')
    parser.add_argument('--weights', default='0.6,0.4',
                       help='Ensemble weights as ml,arima (default: 0.6,0.4)')
    parser.add_argument('--confidence', type=float, default=0.7,
                       help='Confidence threshold for strong signals (default: 0.7)')
    parser.add_argument('--output', help='Output CSV file path (auto-generated if not specified)')
    parser.add_argument('--plot', action='store_true', help='Generate forecast visualization')
    parser.add_argument('--no-save', action='store_true', help='Do not save forecast to CSV')
    
    args = parser.parse_args()
    
    # Parse weights
    try:
        ml_weight, arima_weight = map(float, args.weights.split(','))
        if not np.isclose(ml_weight + arima_weight, 1.0):
            parser.error("Weights must sum to 1.0")
    except ValueError:
        parser.error("Weights must be two comma-separated numbers")
    
    # Validate confidence threshold
    if not 0 < args.confidence < 1:
        parser.error("Confidence threshold must be between 0 and 1")
    
    try:
        # Initialize ensemble forecaster
        forecaster = HybridEnsembleForecaster(
            ml_weight=ml_weight,
            arima_weight=arima_weight,
            confidence_threshold=args.confidence
        )
        
        # Load forecasts
        ml_df = forecaster.load_ml_forecast(args.ml_forecast)
        arima_df = forecaster.load_arima_forecast(args.arima_forecast)
        
        # Generate ensemble forecast
        ensemble_df = forecaster.generate_ensemble_forecast(ml_df, arima_df, args.symbol)
        
        # Save forecast
        if not args.no_save:
            forecaster.save_forecast(ensemble_df, args.output)
        
        # Generate plot
        if args.plot:
            forecaster.plot_forecast(ensemble_df, save_plot=True)
        
        logger.info(f"\n{'='*60}")
        logger.info("Hybrid Ensemble Forecasting Complete")
        logger.info(f"{'='*60}\n")
        
        return 0
        
    except Exception as e:
        logger.error(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())
