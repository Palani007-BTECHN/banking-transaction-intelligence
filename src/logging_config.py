"""Centralized logging configuration."""

from __future__ import annotations

import logging
from pathlib import Path

from config.settings import PATHS


def get_logger(name: str, log_file: str = "pipeline.log") -> logging.Logger:
    """Return a configured logger writing to console and logs/<log_file>."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    PATHS.logs_dir.mkdir(parents=True, exist_ok=True)
    log_path: Path = PATHS.logs_dir / log_file

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(logging.INFO)
    stream_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    logger.propagate = False
    return logger
