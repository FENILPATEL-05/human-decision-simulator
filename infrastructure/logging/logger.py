"""
Infrastructure layer: Structured logging.

Provides a factory function that returns a logger configured to write:
- Coloured, human-readable output to the console (stdout).
- Machine-readable JSON Lines to a rotating file.

All loggers share the root ``nars_agent`` namespace so that the log level
can be controlled from a single environment variable or config key.
"""

from __future__ import annotations

import json
import logging
import logging.handlers
import os
import sys
from pathlib import Path
from typing import Optional


# ---------------------------------------------------------------------------
# JSON Lines formatter
# ---------------------------------------------------------------------------


class JSONLFormatter(logging.Formatter):
    """Emit one JSON object per log record (JSON Lines format).

    Fields emitted: ``timestamp``, ``level``, ``logger``, ``message``,
    plus any ``extra`` keyword arguments passed to the log call.
    """

    def format(self, record: logging.LogRecord) -> str:  # noqa: A003
        payload = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # Attach extra fields (e.g. state, action, scores)
        extras = {
            k: v
            for k, v in record.__dict__.items()
            if k
            not in {
                "name",
                "msg",
                "args",
                "created",
                "relativeCreated",
                "msecs",
                "pathname",
                "filename",
                "module",
                "exc_info",
                "exc_text",
                "stack_info",
                "lineno",
                "funcName",
                "levelname",
                "levelno",
                "thread",
                "threadName",
                "processName",
                "process",
                "taskName",
                "message",
            }
        }
        if extras:
            payload["extra"] = extras
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


# ---------------------------------------------------------------------------
# Coloured console formatter
# ---------------------------------------------------------------------------

_LEVEL_COLORS = {
    "DEBUG": "\033[36m",       # Cyan
    "INFO": "\033[32m",        # Green
    "WARNING": "\033[33m",     # Yellow
    "ERROR": "\033[31m",       # Red
    "CRITICAL": "\033[35m",    # Magenta
}
_RESET = "\033[0m"


class ColorConsoleFormatter(logging.Formatter):
    """Console formatter with ANSI colour codes for log levels."""

    _FMT = "%(asctime)s  %(levelname)-8s  %(name)s  %(message)s"

    def format(self, record: logging.LogRecord) -> str:  # noqa: A003
        color = _LEVEL_COLORS.get(record.levelname, "")
        record.levelname = f"{color}{record.levelname}{_RESET}"
        return super().format(record)


# ---------------------------------------------------------------------------
# Public factory
# ---------------------------------------------------------------------------

_ROOT_LOGGER_NAME = "nars_agent"


def get_logger(
    name: str,
    log_dir: Optional[str] = None,
    level: str = "INFO",
    max_bytes: int = 5 * 1024 * 1024,  # 5 MB
    backup_count: int = 3,
) -> logging.Logger:
    """Create (or retrieve) a named logger under the ``nars_agent`` hierarchy.

    First call with a given *name* configures handlers; subsequent calls
    return the cached logger.

    Args:
        name:         Sub-logger name (e.g. ``"agent"``, ``"nars"``).
        log_dir:      Directory for log files.  Defaults to ``./logs``.
                      Pass ``None`` to disable file logging.
        level:        Minimum log level string (DEBUG / INFO / WARNING …).
        max_bytes:    Maximum size of each rotating log file.
        backup_count: Number of backup files to retain.

    Returns:
        Configured :class:`logging.Logger` instance.
    """
    full_name = f"{_ROOT_LOGGER_NAME}.{name}"
    logger = logging.getLogger(full_name)

    # Only configure once
    if logger.handlers:
        return logger

    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logger.setLevel(numeric_level)
    logger.propagate = False

    # --- Console handler ---
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    use_color = sys.stdout.isatty() and os.name != "nt"
    if use_color:
        console_handler.setFormatter(
            ColorConsoleFormatter(
                fmt="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
                datefmt="%H:%M:%S",
            )
        )
    else:
        console_handler.setFormatter(
            logging.Formatter(
                fmt="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
                datefmt="%H:%M:%S",
            )
        )
    logger.addHandler(console_handler)

    # --- File handler (JSON Lines) ---
    if log_dir is not None:
        log_path = Path(log_dir)
        log_path.mkdir(parents=True, exist_ok=True)
        file_path = log_path / f"{name}.jsonl"
        file_handler = logging.handlers.RotatingFileHandler(
            filename=str(file_path),
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(JSONLFormatter())
        logger.addHandler(file_handler)

    return logger
