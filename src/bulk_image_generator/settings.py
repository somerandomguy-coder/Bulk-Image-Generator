from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .paths import app_data_root

DEFAULT_WARNING_THRESHOLD = 20
MAX_RECENT_BATCHES = 50


@dataclass
class AppSettings:
    warning_enabled: bool = True
    warning_threshold: int = DEFAULT_WARNING_THRESHOLD
    recent_batches: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "warning_enabled": self.warning_enabled,
            "warning_threshold": self.warning_threshold,
            "recent_batches": self.recent_batches[:MAX_RECENT_BATCHES],
        }


class SettingsStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (app_data_root() / "settings.json")

    def load(self) -> AppSettings:
        if not self.path.exists():
            return AppSettings()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return AppSettings()

        threshold = data.get("warning_threshold", DEFAULT_WARNING_THRESHOLD)
        try:
            threshold = max(1, int(threshold))
        except (TypeError, ValueError):
            threshold = DEFAULT_WARNING_THRESHOLD

        recent = data.get("recent_batches", [])
        if not isinstance(recent, list):
            recent = []

        return AppSettings(
            warning_enabled=bool(data.get("warning_enabled", True)),
            warning_threshold=threshold,
            recent_batches=[
                item for item in recent[:MAX_RECENT_BATCHES] if isinstance(item, dict)
            ],
        )

    def save(self, settings: AppSettings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.path.with_suffix(".tmp")
        tmp_path.write_text(
            json.dumps(settings.to_dict(), indent=2), encoding="utf-8"
        )
        tmp_path.replace(self.path)

    def update_warning(self, enabled: bool, threshold: int) -> AppSettings:
        settings = self.load()
        settings.warning_enabled = bool(enabled)
        settings.warning_threshold = max(1, int(threshold))
        self.save(settings)
        return settings

    def add_recent_batch(self, item: dict[str, Any]) -> AppSettings:
        settings = self.load()
        path = item.get("path")
        settings.recent_batches = [
            existing
            for existing in settings.recent_batches
            if existing.get("path") != path
        ]
        settings.recent_batches.insert(0, item)
        settings.recent_batches = settings.recent_batches[:MAX_RECENT_BATCHES]
        self.save(settings)
        return settings
