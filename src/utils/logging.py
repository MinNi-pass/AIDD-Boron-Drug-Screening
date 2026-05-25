"""Logging helpers shared by command-line modules and the pipeline runner."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path


def configure_cli_logging(verbose: bool) -> None:
    """Configure root logging for a command-line module."""
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def configure_pipeline_logging(verbose: bool, log_dir: Path | None = None) -> Path:
    """Configure file plus console logging for a pipeline run."""
    target_log_dir = log_dir or Path("logs")
    target_log_dir.mkdir(parents=True, exist_ok=True)
    log_path = target_log_dir / f"pipeline_{datetime.now().strftime('%Y%m%d')}.log"

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.setLevel(logging.DEBUG if verbose else logging.INFO)

    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    root_logger.addHandler(stream_handler)
    return log_path
