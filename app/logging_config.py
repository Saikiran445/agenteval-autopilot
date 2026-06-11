"""Logging configuration for AgentEval Autopilot."""

import logging
import os
import sys
from pathlib import Path

LOG_DIR = Path(__file__).parent.parent / "logs"


def setup_logging(level: str = "INFO") -> None:
    """Configure logging to both console and file."""
    LOG_DIR.mkdir(exist_ok=True)

    log_level = getattr(logging, level.upper(), logging.INFO)

    # Root logger
    root = logging.getLogger()
    root.setLevel(log_level)

    # Clear existing handlers
    root.handlers.clear()

    # Console handler
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(log_level)
    console_fmt = logging.Formatter(
        "%(asctime)s %(levelname)-8s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    console.setFormatter(console_fmt)
    root.addHandler(console)

    # File handler — app.log
    app_file = logging.FileHandler(str(LOG_DIR / "app.log"), mode="a")
    app_file.setLevel(log_level)
    file_fmt = logging.Formatter(
        "%(asctime)s %(levelname)-8s %(name)s [%(filename)s:%(lineno)d]: %(message)s",
    )
    app_file.setFormatter(file_fmt)
    root.addHandler(app_file)

    # Uvicorn access log → separate file
    uvicorn_access = logging.getLogger("uvicorn.access")
    access_file = logging.FileHandler(str(LOG_DIR / "uvicorn_access.log"), mode="a")
    access_file.setLevel(logging.INFO)
    access_file.setFormatter(file_fmt)
    uvicorn_access.addHandler(access_file)

    # Uvicorn error log
    uvicorn_error = logging.getLogger("uvicorn.error")
    uvicorn_error.addHandler(app_file)

    # Quieten noisy libraries
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("opentelemetry").setLevel(logging.WARNING)

    logging.info("Logging initialized → %s", LOG_DIR)
