"""
Monitoring module for data and model drift detection
Uses Evidently for comprehensive monitoring
"""

from .drift_detector import DriftDetector

__all__ = ["DriftDetector"]
