"""Structured logger — JSON-formatted logs with context and levels.

Uses loguru under the hood for rich output, with a JSON sink for production.
"""

import os
import sys
import json
import logging
from datetime import datetime, timezone
from typing import Any

from loguru import logger as loguru_logger

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
LOG_FORMAT = os.getenv("LOG_FORMAT", "json")  # "json" or "text"
LOG_FILE = os.getenv("LOG_FILE", "")


def _json_sink(message):
    """Custom sink that outputs structured JSON logs."""
    record = message.record
    log_entry = {
        "timestamp": record["time"].isoformat(),
        "level": record["level"].name,
        "message": record["message"],
        "module": record["module"],
        "function": record["function"],
        "line": record["line"],
    }
    # Add extra fields
    if record.get("extra"):
        log_entry.update(record["extra"])
    # Add exception info
    if record.get("exception"):
        log_entry["exception"] = str(record["exception"])
    print(json.dumps(log_entry, default=str), file=sys.stderr)


def setup_logger() -> None:
    """Configure the global logger."""
    loguru_logger.remove()
    if LOG_FORMAT == "json":
        loguru_logger.add(_json_sink, level=LOG_LEVEL)
    else:
        loguru_logger.add(
            sys.stderr,
            level=LOG_LEVEL,
            format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        )
    if LOG_FILE:
        loguru_logger.add(LOG_FILE, level=LOG_LEVEL, rotation="10 MB", retention="7 days")


setup_logger()


class StructuredLogger:
    """Wrapper around loguru with context support."""

    def __init__(self, name: str = "aios") -> None:
        self._logger = loguru_logger.bind(component=name)
        self._name = name

    def _log_with_context(self, level: str, message: str, **kwargs: Any) -> None:
        """Log with extra context fields."""
        extra = {k: v for k, v in kwargs.items() if v is not None}
        self._logger.log(level, message, **extra)

    def debug(self, message: str, **kwargs: Any) -> None:
        self._log_with_context("DEBUG", message, **kwargs)

    def info(self, message: str, **kwargs: Any) -> None:
        self._log_with_context("INFO", message, **kwargs)

    def warning(self, message: str, **kwargs: Any) -> None:
        self._log_with_context("WARNING", message, **kwargs)

    def error(self, message: str, **kwargs: Any) -> None:
        self._log_with_context("ERROR", message, **kwargs)

    def critical(self, message: str, **kwargs: Any) -> None:
        self._log_with_context("CRITICAL", message, **kwargs)

    def bind(self, **kwargs: Any) -> "StructuredLogger":
        """Create a child logger with bound context."""
        child = StructuredLogger(self._name)
        child._logger = self._logger.bind(**kwargs)
        return child


def get_logger(name: str = "aios") -> StructuredLogger:
    """Get a named structured logger."""
    return StructuredLogger(name)
