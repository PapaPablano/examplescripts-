#!/usr/bin/env python3
"""
Data validation schemas using Pydantic.
Ensures data quality and integrity for stock market data.
"""

from pydantic import BaseModel, validator, Field, root_validator
from typing import List, Optional, Dict, Any
from datetime import datetime


class OHLCV(BaseModel):
    """OHLCV (Open, High, Low, Close, Volume) data point validation."""

    timestamp: datetime
    open: float = Field(..., gt=0, description="Opening price must be positive")
    high: float = Field(..., gt=0, description="High price must be positive")
    low: float = Field(..., gt=0, description="Low price must be positive")
    close: float = Field(..., gt=0, description="Closing price must be positive")
    volume: int = Field(..., ge=0, description="Volume must be non-negative")

    @root_validator(skip_on_failure=True)
    def validate_ohlc_relationships(cls, values):
        """Validate OHLC price relationships after all fields are set."""
        open_price = values.get("open")
        high = values.get("high")
        low = values.get("low")
        close = values.get("close")

        if all([open_price, high, low, close]):
            # High must be >= Low
            if high < low:
                raise ValueError(f"High ({high}) must be >= Low ({low})")

            # High must be >= max(Open, Close)
            max_oc = max(open_price, close)
            if high < max_oc:
                raise ValueError(
                    f"High ({high}) must be >= max(Open, Close) ({max_oc})"
                )

            # Low must be <= min(Open, Close)
            min_oc = min(open_price, close)
            if low > min_oc:
                raise ValueError(f"Low ({low}) must be <= min(Open, Close) ({min_oc})")

        return values

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class StockData(BaseModel):
    """Complete stock data including OHLCV and optional features."""

    symbol: str = Field(
        ..., min_length=1, max_length=10, description="Stock ticker symbol"
    )
    data: List[OHLCV] = Field(..., description="OHLCV data points")
    features: Optional[Dict[str, Any]] = Field(
        default=None, description="Computed technical indicators and features"
    )
    metadata: Optional[Dict[str, Any]] = Field(
        default=None, description="Additional metadata (source, fetch_time, etc.)"
    )

    @validator("symbol")
    def symbol_uppercase(cls, v):
        """Ensure symbol is uppercase."""
        return v.upper().strip()

    @validator("data")
    def data_chronological(cls, v):
        """Ensure data is in chronological order."""
        if len(v) > 1:
            timestamps = [point.timestamp for point in v]
            if timestamps != sorted(timestamps):
                raise ValueError("Data must be in chronological order")
        return v

    @validator("data")
    def no_duplicate_timestamps(cls, v):
        """Ensure no duplicate timestamps."""
        timestamps = [point.timestamp for point in v]
        if len(timestamps) != len(set(timestamps)):
            raise ValueError("Data contains duplicate timestamps")
        return v


class PredictionData(BaseModel):
    """Validation for model predictions."""

    symbol: str
    timestamp: datetime
    predicted_price: float = Field(..., gt=0)
    confidence: float = Field(
        ..., ge=0, le=1, description="Confidence score between 0 and 1"
    )
    model_name: str
    features_used: Optional[List[str]] = None

    @validator("symbol")
    def symbol_uppercase(cls, v):
        """Ensure symbol is uppercase."""
        return v.upper().strip()


class TradeSignal(BaseModel):
    """Validation for trading signals."""

    symbol: str
    timestamp: datetime
    signal: str  # BUY, SELL, or HOLD
    strength: float = Field(
        ..., ge=0, le=1, description="Signal strength between 0 and 1"
    )
    price: float = Field(..., gt=0)
    reason: Optional[str] = None
    indicators: Optional[Dict[str, float]] = None

    @validator("symbol")
    def symbol_uppercase(cls, v):
        """Ensure symbol is uppercase."""
        return v.upper().strip()

    @validator("signal")
    def signal_valid(cls, v):
        """Ensure signal is one of: BUY, SELL, HOLD."""
        if v.upper() not in ["BUY", "SELL", "HOLD"]:
            raise ValueError("Signal must be BUY, SELL, or HOLD")
        return v.upper()


class BacktestResult(BaseModel):
    """Validation for backtest results."""

    strategy_name: str
    symbol: str
    start_date: datetime
    end_date: datetime
    initial_capital: float = Field(..., gt=0)
    final_capital: float = Field(..., gt=0)
    total_return: float
    sharpe_ratio: Optional[float] = None
    max_drawdown: Optional[float] = Field(None, le=0)
    num_trades: int = Field(..., ge=0)
    win_rate: Optional[float] = Field(None, ge=0, le=1)

    @validator("end_date")
    def end_after_start(cls, v, values):
        """Ensure end_date is after start_date."""
        if "start_date" in values:
            if v <= values["start_date"]:
                raise ValueError("end_date must be after start_date")
        return v


def validate_ohlcv_dataframe(df):
    """
    Validate a pandas DataFrame containing OHLCV data.

    Args:
        df: DataFrame with columns [timestamp, open, high, low, close, volume]

    Returns:
        List of validation errors (empty if valid)
    """
    errors = []

    # Check required columns
    required_cols = ["timestamp", "open", "high", "low", "close", "volume"]
    missing_cols = set(required_cols) - set(df.columns)
    if missing_cols:
        errors.append(f"Missing required columns: {missing_cols}")
        return errors

    # Check for nulls
    null_counts = df[required_cols].isnull().sum()
    if null_counts.any():
        errors.append(f"Null values found: {null_counts[null_counts > 0].to_dict()}")

    # Check for negative prices
    price_cols = ["open", "high", "low", "close"]
    for col in price_cols:
        if (df[col] <= 0).any():
            errors.append(f"{col} contains non-positive values")

    # Check for negative volume
    if (df["volume"] < 0).any():
        errors.append("Volume contains negative values")

    # Check high >= low
    if (df["high"] < df["low"]).any():
        errors.append("High is less than Low in some rows")

    # Check high >= max(open, close)
    max_oc = df[["open", "close"]].max(axis=1)
    if (df["high"] < max_oc).any():
        errors.append("High is less than max(Open, Close) in some rows")

    # Check low <= min(open, close)
    min_oc = df[["open", "close"]].min(axis=1)
    if (df["low"] > min_oc).any():
        errors.append("Low is greater than min(Open, Close) in some rows")

    return errors


# Convenience function for validation
def validate_stock_data(
    symbol: str,
    data: List[dict],
    features: Optional[dict] = None,
    metadata: Optional[dict] = None,
) -> StockData:
    """
    Validate stock data and return StockData model.

    Args:
        symbol: Stock ticker symbol
        data: List of OHLCV dictionaries
        features: Optional features dictionary
        metadata: Optional metadata dictionary

    Returns:
        Validated StockData model

    Raises:
        ValidationError: If data is invalid
    """
    # Convert dict list to OHLCV models
    ohlcv_data = [OHLCV(**d) for d in data]
    return StockData(
        symbol=symbol, data=ohlcv_data, features=features, metadata=metadata
    )
