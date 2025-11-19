#!/usr/bin/env python3
"""
Kaggle-Inspired Trading Dashboard
Three-tier architecture for ML-powered market analysis
"""

__version__ = "1.0.0"
__author__ = "Trading Analytics Team"

# Export key components
from .data.data_service import DataService
from .models.model_service import ModelService
from .api.api_handler import APIHandler

__all__ = ["DataService", "ModelService", "APIHandler"]
