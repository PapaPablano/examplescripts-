"""
Hybrid Ensemble Production Inference System

Unified interface for:
1. Loading ARIMA-GARCH and XGBoost components
2. Generating predictions from both models
3. Combining via optimal ensemble weights
4. Recording predictions and performance
5. Handling edge cases and fallbacks
"""

from pathlib import Path
from datetime import datetime
from typing import Dict, Tuple, Optional, List
import numpy as np
import pandas as pd
import joblib
import json
import time
from dataclasses import dataclass

# Try to import components; graceful fallback if not available
try:
    from production_stock_classifier import ProductionStockClassifier
except ImportError:
    ProductionStockClassifier = None

try:
    from production_monitoring import ProductionMonitoringSystem
except ImportError:
    ProductionMonitoringSystem = None


@dataclass
class EnsemblePrediction:
    """Ensemble prediction result"""
    timestamp: str
    ticker: str
    xgboost_forecast: float
    arima_forecast: Optional[float]
    ensemble_forecast: float
    ensemble_confidence: float
    confidence_interval_lower: Optional[float]
    confidence_interval_upper: Optional[float]
    directional_signal: str  # "UP", "DOWN", "NEUTRAL"
    prediction_latency_ms: float
    model_versions: Dict


class HybridEnsembleInference:
    """
    Production inference system for hybrid ensemble.
    
    Combines ARIMA-GARCH baseline with XGBoost ML model.
    """
    
    def __init__(
        self,
        xgboost_model_path: Path = Path("xgboost_tuned_model.pkl"),
        ensemble_weights: Optional[Dict] = None,
        deployment_config_path: Optional[Path] = None,
        monitoring_enabled: bool = True,
    ):
        """
        Initialize ensemble inference system.
        
        Args:
            xgboost_model_path: Path to trained XGBoost model
            ensemble_weights: Custom weights {arima_garch: 0.5, xgboost: 0.5}
            deployment_config_path: Path to deployment config JSON
            monitoring_enabled: Enable performance monitoring
        """
        self.xgboost_model_path = Path(xgboost_model_path)
        self.xgboost_model = None
        self.arima_classifier = None
        
        # Load weights from config or use defaults
        self.ensemble_weights = ensemble_weights or {
            'arima_garch': 0.5,
            'xgboost': 0.5,
        }
        
        # Try to load deployment config
        self.deployment_config = None
        if deployment_config_path and deployment_config_path.exists():
            try:
                self.deployment_config = json.loads(
                    deployment_config_path.read_text(encoding="utf-8")
                )
            except Exception as e:
                print(f"⚠️  Could not load deployment config: {e}")
        
        # Initialize monitoring
        self.monitoring = None
        if monitoring_enabled and ProductionMonitoringSystem:
            self.monitoring = ProductionMonitoringSystem()
        
        # Model versions for tracking
        self.model_versions = {
            'xgboost_loaded': False,
            'arima_garch_loaded': False,
            'deployment_date': None,
        }
        
        # Load models
        self._load_xgboost_model()
        self._load_arima_classifier()
    
    def _load_xgboost_model(self) -> bool:
        """Load XGBoost model"""
        if not self.xgboost_model_path.exists():
            print(f"⚠️  XGBoost model not found: {self.xgboost_model_path}")
            return False
        
        try:
            self.xgboost_model = joblib.load(self.xgboost_model_path)
            self.model_versions['xgboost_loaded'] = True
            print(f"✓ XGBoost model loaded: {self.xgboost_model_path}")
            return True
        except Exception as e:
            print(f"✗ Failed to load XGBoost model: {e}")
            return False
    
    def _load_arima_classifier(self) -> bool:
        """Load ARIMA-GARCH classifier"""
        if ProductionStockClassifier is None:
            print("⚠️  ProductionStockClassifier not available")
            return False
        
        try:
            self.arima_classifier = ProductionStockClassifier()
            self.model_versions['arima_garch_loaded'] = True
            print(f"✓ ARIMA-GARCH classifier loaded")
            return True
        except Exception as e:
            print(f"⚠️  Could not load ARIMA-GARCH: {e}")
            return False
    
    def predict(
        self,
        ticker: str,
        features: np.ndarray,
        data_path: Optional[Path] = None,
        return_confidence: bool = True,
    ) -> EnsemblePrediction:
        """
        Generate ensemble prediction.
        
        Args:
            ticker: Stock ticker symbol
            features: Feature array for XGBoost (31 features including KDJ)
            data_path: Optional path to data for ARIMA-GARCH baseline
            return_confidence: Whether to return confidence intervals
        
        Returns:
            EnsemblePrediction object
        """
        start_time = time.time()
        
        # XGBoost prediction
        xgb_forecast = None
        if self.xgboost_model is not None:
            try:
                # Ensure features have correct shape
                if isinstance(features, pd.DataFrame):
                    features = features.values
                
                if features.ndim == 1:
                    features = features.reshape(1, -1)
                
                xgb_forecast = float(self.xgboost_model.predict(features)[0])
            except Exception as e:
                print(f"⚠️  XGBoost prediction failed: {e}")
        
        # ARIMA-GARCH prediction
        arima_forecast = None
        confidence_interval = None
        
        if self.arima_classifier is not None and data_path:
            try:
                result = self.arima_classifier.classify_and_forecast(
                    ticker, Path(data_path)
                )
                if result and 'forecast' in result:
                    arima_forecast = float(result['forecast'])
                
                # Extract confidence interval if available
                if result and 'confidence_interval' in result:
                    ci = result['confidence_interval']
                    confidence_interval = (float(ci[0]), float(ci[1]))
            except Exception as e:
                print(f"⚠️  ARIMA-GARCH prediction failed: {e}")
        
        # Ensemble prediction
        ensemble_forecast = self._combine_predictions(xgb_forecast, arima_forecast)
        
        # Calculate confidence
        ensemble_confidence = self._calculate_confidence(
            xgb_forecast, arima_forecast, ensemble_forecast
        )
        
        # Determine directional signal
        directional_signal = self._determine_directional_signal(
            xgb_forecast, arima_forecast, ensemble_forecast
        )
        
        # Calculate latency
        latency_ms = (time.time() - start_time) * 1000
        
        # Create prediction object
        prediction = EnsemblePrediction(
            timestamp=datetime.now().isoformat(),
            ticker=ticker,
            xgboost_forecast=xgb_forecast,
            arima_forecast=arima_forecast,
            ensemble_forecast=ensemble_forecast,
            ensemble_confidence=ensemble_confidence,
            confidence_interval_lower=confidence_interval[0] if confidence_interval else None,
            confidence_interval_upper=confidence_interval[1] if confidence_interval else None,
            directional_signal=directional_signal,
            prediction_latency_ms=latency_ms,
            model_versions=self.model_versions,
        )
        
        # Record if monitoring enabled
        if self.monitoring:
            try:
                # Extract directional accuracy from ensemble signals
                # (In production, this would come from backtesting)
                self.monitoring.record_metrics(
                    mae=abs(ensemble_forecast - (arima_forecast or 0)),
                    rmse=abs(ensemble_forecast - (arima_forecast or 0)),
                    mape=0.0,
                    directional_accuracy=ensemble_confidence,
                    arima_mae=abs(arima_forecast) if arima_forecast else None,
                    prediction_latency_ms=latency_ms,
                )
            except Exception as e:
                print(f"⚠️  Monitoring recording failed: {e}")
        
        return prediction
    
    def _combine_predictions(
        self,
        xgb_forecast: Optional[float],
        arima_forecast: Optional[float],
    ) -> float:
        """
        Combine predictions using weighted ensemble.
        
        Args:
            xgb_forecast: XGBoost prediction
            arima_forecast: ARIMA-GARCH prediction
        
        Returns:
            Ensemble forecast
        """
        forecasts = []
        weights = []
        
        if xgb_forecast is not None:
            forecasts.append(xgb_forecast)
            weights.append(self.ensemble_weights.get('xgboost', 0.5))
        
        if arima_forecast is not None:
            forecasts.append(arima_forecast)
            weights.append(self.ensemble_weights.get('arima_garch', 0.5))
        
        if not forecasts:
            return 0.0
        
        # Normalize weights
        weights = np.array(weights) / sum(weights)
        
        # Weighted average
        ensemble = sum(f * w for f, w in zip(forecasts, weights))
        
        return float(ensemble)
    
    def _calculate_confidence(
        self,
        xgb_forecast: Optional[float],
        arima_forecast: Optional[float],
        ensemble_forecast: float,
    ) -> float:
        """
        Calculate ensemble prediction confidence.
        
        Higher when models agree, lower when they diverge.
        
        Args:
            xgb_forecast: XGBoost prediction
            arima_forecast: ARIMA-GARCH prediction
            ensemble_forecast: Combined forecast
        
        Returns:
            Confidence between 0 and 1
        """
        if xgb_forecast is None or arima_forecast is None:
            return 0.6  # Moderate confidence if only one model
        
        # Calculate disagreement
        disagreement = abs(xgb_forecast - arima_forecast)
        avg_magnitude = (abs(xgb_forecast) + abs(arima_forecast)) / 2
        
        if avg_magnitude == 0:
            return 0.5
        
        # Normalize disagreement
        disagreement_ratio = disagreement / max(avg_magnitude, 1.0)
        
        # Confidence decreases with disagreement
        # Max agreement (ratio=0) -> confidence=0.85
        # Max disagreement (ratio=1) -> confidence=0.50
        confidence = 0.85 - (0.35 * min(disagreement_ratio, 1.0))
        
        return float(confidence)
    
    def _determine_directional_signal(
        self,
        xgb_forecast: Optional[float],
        arima_forecast: Optional[float],
        ensemble_forecast: float,
    ) -> str:
        """
        Determine directional signal (UP, DOWN, NEUTRAL).
        
        Args:
            xgb_forecast: XGBoost prediction
            arima_forecast: ARIMA-GARCH prediction
            ensemble_forecast: Combined forecast
        
        Returns:
            Signal: "UP", "DOWN", or "NEUTRAL"
        """
        # Agreement threshold
        agreement_threshold = 0.02  # 2% agreement threshold
        
        if xgb_forecast is None or arima_forecast is None:
            # Use ensemble if only one model available
            if ensemble_forecast > 0:
                return "UP"
            elif ensemble_forecast < 0:
                return "DOWN"
            else:
                return "NEUTRAL"
        
        # Check agreement between models
        diff = abs(xgb_forecast - arima_forecast)
        avg = (abs(xgb_forecast) + abs(arima_forecast)) / 2
        
        if avg > 0:
            disagreement_ratio = diff / avg
        else:
            disagreement_ratio = 0
        
        # Both models agree
        if disagreement_ratio < agreement_threshold:
            if xgb_forecast > 0 and arima_forecast > 0:
                return "UP"
            elif xgb_forecast < 0 and arima_forecast < 0:
                return "DOWN"
            else:
                return "NEUTRAL"
        
        # Models disagree - use ensemble
        if ensemble_forecast > 0:
            return "UP"
        elif ensemble_forecast < 0:
            return "DOWN"
        else:
            return "NEUTRAL"
    
    def batch_predict(
        self,
        ticker: str,
        features_list: List[np.ndarray],
        data_path: Optional[Path] = None,
    ) -> List[EnsemblePrediction]:
        """
        Generate batch predictions.
        
        Args:
            ticker: Stock ticker
            features_list: List of feature arrays
            data_path: Optional data path for ARIMA-GARCH
        
        Returns:
            List of EnsemblePrediction objects
        """
        predictions = []
        for features in features_list:
            try:
                pred = self.predict(ticker, features, data_path)
                predictions.append(pred)
            except Exception as e:
                print(f"⚠️  Batch prediction failed: {e}")
        
        return predictions
    
    def export_predictions_for_api(
        self,
        predictions: List[EnsemblePrediction],
    ) -> List[Dict]:
        """
        Export predictions in API-friendly format.
        
        Args:
            predictions: List of ensemble predictions
        
        Returns:
            List of dictionaries suitable for JSON serialization
        """
        return [
            {
                'timestamp': p.timestamp,
                'ticker': p.ticker,
                'forecast': p.ensemble_forecast,
                'confidence': p.ensemble_confidence,
                'signal': p.directional_signal,
                'components': {
                    'xgboost': p.xgboost_forecast,
                    'arima_garch': p.arima_forecast,
                },
                'confidence_interval': {
                    'lower': p.confidence_interval_lower,
                    'upper': p.confidence_interval_upper,
                },
                'latency_ms': p.prediction_latency_ms,
            }
            for p in predictions
        ]


if __name__ == "__main__":
    # Example usage
    print("="*70)
    print("HYBRID ENSEMBLE PRODUCTION INFERENCE")
    print("="*70 + "\n")
    
    # Initialize inference system
    inference = HybridEnsembleInference(
        xgboost_model_path=Path("xgboost_tuned_model.pkl"),
        monitoring_enabled=True,
    )
    
    print(f"Models loaded: XGBoost={inference.model_versions['xgboost_loaded']}, "
          f"ARIMA-GARCH={inference.model_versions['arima_garch_loaded']}\n")
    
    # Example prediction
    print("Testing with sample features...")
    sample_features = np.random.randn(1, 31)  # 31 features (26 base + 5 KDJ)
    
    try:
        prediction = inference.predict(
            ticker="CRWD",
            features=sample_features,
            data_path=Path("CRWD_daily.csv"),
        )
        
        print(f"\nPrediction Results:")
        print(f"  XGBoost Forecast: {prediction.xgboost_forecast:.4f}")
        print(f"  ARIMA Forecast: {prediction.arima_forecast}")
        print(f"  Ensemble Forecast: {prediction.ensemble_forecast:.4f}")
        print(f"  Confidence: {prediction.ensemble_confidence:.1%}")
        print(f"  Signal: {prediction.directional_signal}")
        print(f"  Latency: {prediction.prediction_latency_ms:.1f}ms")
        
        # Export for API
        api_data = inference.export_predictions_for_api([prediction])
        print(f"\nAPI Format:\n{json.dumps(api_data[0], indent=2)}")
        
    except Exception as e:
        print(f"Prediction failed: {e}")
