#!/usr/bin/env python3
"""
FastAPI service exposing ML predictions.

Run: uvicorn kaggle_inspired_dashboard.api.stock_api:app --reload
"""

from __future__ import annotations

import logging
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from kaggle_inspired_dashboard.data.data_service import DataService
from kaggle_inspired_dashboard.models.model_service import ModelService

logger = logging.getLogger(__name__)


class PredictionRequest(BaseModel):
    symbol: str = Field(..., description="Ticker symbol, e.g. AAPL")
    timeframe: str = Field("1d", description="Data resolution: one of ['1d','4h','1h']")
    lookback_days: int = Field(365, ge=30, le=2000)
    advanced: bool = Field(
        True, description="Use advanced feature engineering when available"
    )


class PredictionResponse(BaseModel):
    symbol: str
    timeframe: str
    lookback_days: int
    index: List[str]
    predictions: List[float]
    lower_bound: Optional[List[float]] = None
    upper_bound: Optional[List[float]] = None
    confidence: Optional[List[float]] = None


def _init_services() -> tuple[DataService, ModelService]:
    """Initialize and return shared service instances."""
    return DataService(), ModelService()


# Shared instances (simple module-level cache)
_data_service, _model_service = _init_services()


app = FastAPI(title="ML Stock API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/predict", response_model=PredictionResponse)
def predict(req: PredictionRequest):
    try:
        # Fetch & engineer features
        features = _data_service.fetch_and_process(
            req.symbol,
            timeframe=req.timeframe,
            lookback_days=req.lookback_days,
            advanced=req.advanced,
        )

        if features is None or features.empty:
            raise HTTPException(status_code=404, detail="No data/features found")

        # Generate predictions
        result = _model_service.predict(features, symbol=req.symbol)
        if result is None or "predictions" not in result:
            raise HTTPException(status_code=500, detail="Prediction failed")

        idx = [i.isoformat() for i in features.index]
        resp = PredictionResponse(
            symbol=req.symbol,
            timeframe=req.timeframe,
            lookback_days=req.lookback_days,
            index=idx,
            predictions=[float(x) for x in result["predictions"].tolist()],
            lower_bound=(
                [float(x) for x in result["lower_bound"].tolist()]
                if "lower_bound" in result
                else None
            ),
            upper_bound=(
                [float(x) for x in result["upper_bound"].tolist()]
                if "upper_bound" in result
                else None
            ),
            confidence=(
                [float(x) for x in result["confidence"].tolist()]
                if "confidence" in result
                else None
            ),
        )
        return resp

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("/predict failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
