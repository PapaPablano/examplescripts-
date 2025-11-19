#!/usr/bin/env python3
"""
Centralized logging configuration for the dashboard application.
Provides structured logging with file rotation and different log levels.

Usage:
    from kaggle_inspired_dashboard.logging_config import get_logger

    logger = get_logger(__name__)
    logger.info("Analysis started")
    logger.error("Prediction failed", exc_info=True)
"""

import logging
import logging.handlers
from pathlib import Path
from typing import Optional
import sys


class ColoredFormatter(logging.Formatter):
    """Custom formatter with colors for console output."""

    # ANSI color codes
    COLORS = {
        "DEBUG": "\033[36m",  # Cyan
        "INFO": "\033[32m",  # Green
        "WARNING": "\033[33m",  # Yellow
        "ERROR": "\033[31m",  # Red
        "CRITICAL": "\033[35m",  # Magenta
        "RESET": "\033[0m",  # Reset
    }

    def format(self, record):
        """Format log record with colors."""
        # Add color to level name
        levelname = record.levelname
        if levelname in self.COLORS:
            record.levelname = (
                f"{self.COLORS[levelname]}{levelname}{self.COLORS['RESET']}"
            )

        return super().format(record)


def setup_logging(
    log_level: str = "INFO",
    log_file: Optional[str] = None,
    log_dir: str = "logs",
    max_bytes: int = 10485760,  # 10MB
    backup_count: int = 5,
    enable_console: bool = True,
    enable_file: bool = True,
) -> None:
    """
    Configure logging for the application.

    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Log file name (default: dashboard.log)
        log_dir: Directory for log files
        max_bytes: Maximum size of log file before rotation
        backup_count: Number of backup files to keep
        enable_console: Enable console logging
        enable_file: Enable file logging
    """
    # Create logs directory
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    # Set default log file
    if log_file is None:
        log_file = "dashboard.log"

    log_file_path = log_path / log_file

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))

    # Clear existing handlers
    root_logger.handlers.clear()

    # Console handler with colors
    if enable_console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)

        console_format = ColoredFormatter(
            "%(levelname)-8s | %(name)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
        )
        console_handler.setFormatter(console_format)
        root_logger.addHandler(console_handler)

    # File handler with rotation
    if enable_file:
        file_handler = logging.handlers.RotatingFileHandler(
            log_file_path, maxBytes=max_bytes, backupCount=backup_count
        )
        file_handler.setLevel(getattr(logging, log_level.upper()))

        file_format = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(funcName)s:%(lineno)d | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        file_handler.setFormatter(file_format)
        root_logger.addHandler(file_handler)

    # Log startup
    logging.info("=" * 60)
    logging.info("Logging initialized")
    logging.info(f"Log level: {log_level}")
    if enable_file:
        logging.info(f"Log file: {log_file_path}")
    logging.info("=" * 60)


def get_logger(name: str, level: Optional[str] = None) -> logging.Logger:
    """
    Get a logger instance with the specified name.

    Args:
        name: Name of the logger (typically __name__)
        level: Optional log level override

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)

    if level:
        logger.setLevel(getattr(logging, level.upper()))

    return logger


# Performance logging decorator
def log_performance(logger: logging.Logger):
    """
    Decorator to log function execution time.

    Usage:
        @log_performance(logger)
        def slow_function():
            time.sleep(1)
    """
    import time
    from functools import wraps

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = func(*args, **kwargs)
                elapsed = time.time() - start_time
                logger.debug(f"{func.__name__} completed in {elapsed:.3f}s")
                return result
            except Exception as e:
                elapsed = time.time() - start_time
                logger.error(
                    f"{func.__name__} failed after {elapsed:.3f}s: {e}", exc_info=True
                )
                raise

        return wrapper

    return decorator


# Context manager for logging operations
class LogContext:
    """
    Context manager for logging operation start/end.

    Usage:
        with LogContext(logger, "Loading data"):
            df = load_data()
    """

    def __init__(self, logger: logging.Logger, operation: str):
        self.logger = logger
        self.operation = operation
        self.start_time = None

    def __enter__(self):
        self.start_time = __import__("time").time()
        self.logger.info(f"Starting: {self.operation}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        elapsed = __import__("time").time() - self.start_time

        if exc_type is None:
            self.logger.info(f"Completed: {self.operation} ({elapsed:.3f}s)")
        else:
            self.logger.error(
                f"Failed: {self.operation} ({elapsed:.3f}s) - {exc_val}",
                exc_info=(exc_type, exc_val, exc_tb),
            )

        # Don't suppress exceptions
        return False


# Structured logging helper
def log_with_context(logger: logging.Logger, level: str, message: str, **context):
    """
    Log a message with additional context data.

    Args:
        logger: Logger instance
        level: Log level (info, warning, error, etc.)
        message: Log message
        **context: Additional context key-value pairs
    """
    context_str = " | ".join(f"{k}={v}" for k, v in context.items())
    full_message = f"{message} | {context_str}" if context else message

    log_method = getattr(logger, level.lower())
    log_method(full_message)


# Example usage and testing
if __name__ == "__main__":
    # Setup logging
    setup_logging(log_level="DEBUG", log_file="test.log")

    # Get logger
    logger = get_logger(__name__)

    # Test different log levels
    logger.debug("This is a debug message")
    logger.info("This is an info message")
    logger.warning("This is a warning message")
    logger.error("This is an error message")

    # Test structured logging
    log_with_context(
        logger,
        "info",
        "Stock analysis completed",
        symbol="AAPL",
        mae=2.5,
        rmse=3.2,
        duration_ms=150,
    )

    # Test context manager
    with LogContext(logger, "Data processing"):
        import time

        time.sleep(0.1)

    # Test performance decorator
    @log_performance(logger)
    def test_function():
        import time

        time.sleep(0.2)
        return "done"

    result = test_function()

    print("\n✓ Logging system test complete")
    print("Check logs/test.log for file output")
