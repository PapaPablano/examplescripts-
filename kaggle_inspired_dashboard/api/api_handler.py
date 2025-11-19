#!/usr/bin/env python3
"""
API Handler - Orchestration Layer
Coordinates data and model services for dashboard requests.
INTEGRATED with proven components from original dashboard.
"""

import logging
from typing import Dict, List, Optional
import pandas as pd

# Use integrated service with proven data providers
try:
    from ..data.integrated_service import IntegratedDataService as DataService

    logger = logging.getLogger(__name__)
    logger.info("Using IntegratedDataService (proven data providers)")
except ImportError:
    from ..data.data_service import DataService

    logger = logging.getLogger(__name__)
    logger.warning("Fallback to basic DataService")

from ..models.model_service import ModelService
from ..config import config


class APIHandler:
    """
    Coordinates between data and model layers.
    Provides clean interface for dashboard components.
    """

    def __init__(self):
        """Initialize API handler with services."""
        self.data_service = DataService()
        self.model_service = ModelService()
        logger.info("APIHandler initialized")

    def get_symbol_analysis(
        self, symbol: str, timeframe: str = "1d", lookback_days: int = 365
    ) -> Optional[Dict]:
        """
        Get complete analysis for a symbol.

        Args:
            symbol: Stock symbol
            timeframe: Data resolution
            lookback_days: Historical window

        Returns:
            Dict with raw data, features, predictions, metrics
        """
        try:
            # Fetch and engineer features
            raw_data = self.data_service.fetch_market_data(
                symbol, timeframe, lookback_days
            )
            if raw_data is None or raw_data.empty:
                logger.warning("No data for %s", symbol)
                return None

            features = self.data_service.engineer_features(raw_data)
            if features is None or features.empty:
                logger.warning("Feature engineering failed for %s", symbol)
                return None

            # Generate predictions
            predictions = self.model_service.predict(features, symbol)
            if predictions is None:
                logger.warning("Predictions failed for %s", symbol)
                predictions = {}

            # Backtest performance
            metrics = self.model_service.backtest(features, raw_data["close"])

            # Latest price and prediction
            latest_price = self.data_service.get_latest_price(symbol)
            next_prediction = self.model_service.predict_next_period(features)

            result = {
                "symbol": symbol,
                "timeframe": timeframe,
                "raw_data": raw_data,
                "features": features,
                "predictions": predictions,
                "metrics": metrics,
                "latest_price": latest_price,
                "next_prediction": next_prediction,
            }

            logger.info(
                "Analysis complete for %s: %d data points", symbol, len(raw_data)
            )
            return result

        except Exception as e:
            logger.exception("Analysis failed for %s: %s", symbol, e)
            return None

    def get_batch_analysis(
        self, symbols: List[str], **kwargs
    ) -> Dict[str, Optional[Dict]]:
        """
        Get analysis for multiple symbols.

        Args:
            symbols: List of stock symbols
            **kwargs: Additional arguments for get_symbol_analysis

        Returns:
            Dict mapping symbols to analysis results
        """
        results = {}
        for symbol in symbols:
            results[symbol] = self.get_symbol_analysis(symbol, **kwargs)
        logger.info(
            "Batch analysis complete: %d/%d succeeded",
            sum(1 for v in results.values() if v is not None),
            len(symbols),
        )
        return results

    def get_comparison_matrix(self, symbols: List[str]) -> Optional[pd.DataFrame]:
        """
        Generate comparison matrix for multiple symbols.

        Args:
            symbols: List of stock symbols

        Returns:
            DataFrame with comparison metrics
        """
        try:
            batch_results = self.get_batch_analysis(symbols)

            comparison_data = []
            for symbol, result in batch_results.items():
                if result is None:
                    continue

                row = {
                    "Symbol": symbol,
                    "Latest Price": result.get("latest_price"),
                    "Predicted Price": result.get("next_prediction", {}).get("price"),
                    "Confidence": result.get("next_prediction", {}).get("confidence"),
                    "MAE": result.get("metrics", {}).get("mae"),
                    "RMSE": result.get("metrics", {}).get("rmse"),
                    "R²": result.get("metrics", {}).get("r2"),
                }
                comparison_data.append(row)

            if not comparison_data:
                return None

            df = pd.DataFrame(comparison_data)
            logger.info("Comparison matrix: %d symbols", len(df))
            return df

        except Exception as e:
            logger.exception("Comparison matrix failed: %s", e)
            return None

    def clear_cache(self, symbol: Optional[str] = None) -> None:
        """Clear data cache."""
        self.data_service.clear_cache(symbol)
        logger.info("Cache cleared for %s", symbol or "all symbols")
