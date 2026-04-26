from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "Bulk Image Generator"


def app_data_root() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    if base:
        return Path(base) / APP_NAME
    return Path.home() / ".bulk-image-generator"


def output_root() -> Path:
    return Path.home() / "Pictures" / APP_NAME


def logs_dir() -> Path:
    return app_data_root() / "logs"


def ensure_app_dirs() -> None:
    app_data_root().mkdir(parents=True, exist_ok=True)
    logs_dir().mkdir(parents=True, exist_ok=True)
    output_root().mkdir(parents=True, exist_ok=True)


def resource_path(relative_path: str) -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / relative_path  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent / relative_path
