"""Centralized logging for BatchCrop Pro."""

import logging
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler
from typing import Optional


_loggers: dict = {}


def setup_logger(
    name: str = "batchcrop_pro",
    log_file: Optional[Path] = None,
    level: int = logging.INFO,
) -> logging.Logger:
    if name in _loggers:
        return _loggers[name]

    logger = logging.getLogger(name)
    # Clear any handlers that were added by a previous (partial) setup call
    logger.handlers.clear()
    logger.setLevel(level)

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console = logging.StreamHandler(sys.stdout)
    console.setLevel(level)
    console.setFormatter(fmt)
    logger.addHandler(console)

    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        fh = RotatingFileHandler(log_file, maxBytes=10 * 1024 * 1024, backupCount=3)
        fh.setLevel(level)
        fh.setFormatter(fmt)
        logger.addHandler(fh)

    _loggers[name] = logger
    return logger


def get_logger(name: str = "batchcrop_pro") -> logging.Logger:
    if name not in _loggers:
        return setup_logger(name)
    return _loggers[name]
