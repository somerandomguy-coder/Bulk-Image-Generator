from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from .paths import ensure_app_dirs, logs_dir


def configure_logging() -> logging.Logger:
    ensure_app_dirs()
    logger = logging.getLogger("bulk_image_generator")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if not logger.handlers:
        handler = RotatingFileHandler(
            logs_dir() / "app.log",
            maxBytes=1_000_000,
            backupCount=3,
            encoding="utf-8",
        )
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
        logger.addHandler(handler)

    return logger
