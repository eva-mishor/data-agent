"""Structured logging configuration with JSON file + console handlers."""

from __future__ import annotations

import logging
import logging.config
from pathlib import Path

from pythonjsonlogger.json import JsonFormatter


class _OperationJsonFormatter(JsonFormatter):
    """JSON formatter that ensures every entry includes required fields."""

    def add_fields(
        self,
        log_record: dict,
        record: logging.LogRecord,
        message_dict: dict,
    ) -> None:
        super().add_fields(log_record, record, message_dict)
        # Guarantee required fields exist with sensible defaults
        log_record.setdefault("operation", getattr(record, "operation", "unknown"))
        log_record.setdefault("identifiers", getattr(record, "identifiers", {}))
        log_record.setdefault("outcome", getattr(record, "outcome", "unknown"))


def configure_logging(log_file: Path, verbose: bool = False) -> None:
    """Configure dual-handler logging: JSON file (DEBUG) + console (INFO or DEBUG).

    Args:
        log_file: Path to the JSON log file. Parent directories are created if needed.
        verbose: When True, console handler drops to DEBUG level.
    """
    log_file.parent.mkdir(parents=True, exist_ok=True)

    console_level = "DEBUG" if verbose else "INFO"

    config: dict = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "json": {
                "()": _OperationJsonFormatter,
                "fmt": "%(asctime)s %(levelname)s %(name)s %(message)s",
                "rename_fields": {"asctime": "timestamp", "levelname": "level"},
            },
            "console": {
                "format": "%(asctime)s [%(levelname)-8s] %(name)s: %(message)s",
                "datefmt": "%Y-%m-%dT%H:%M:%S",
            },
        },
        "handlers": {
            "file": {
                "class": "logging.FileHandler",
                "level": "DEBUG",
                "formatter": "json",
                "filename": str(log_file),
                "mode": "a",
                "encoding": "utf-8",
            },
            "console": {
                "class": "logging.StreamHandler",
                "level": console_level,
                "formatter": "console",
                "stream": "ext://sys.stderr",
            },
        },
        "root": {
            "level": "DEBUG",
            "handlers": ["file", "console"],
        },
    }

    logging.config.dictConfig(config)
