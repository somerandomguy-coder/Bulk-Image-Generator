from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Any

from .batch import BatchRequest, BatchRunner
from .cost import IMAGE_OUTPUT_PRICE_USD, estimate_output_cost
from .credentials import ApiKeyStore
from .filenames import sanitize_batch_name
from .gemini import GeminiApiError, GeminiClient, MODEL_NAME
from .paths import ensure_app_dirs, logs_dir, output_root
from .prompts import parse_csv_columns, parse_csv_prompts, parse_prompt_lines, preview_prompts
from .settings import SettingsStore


class AppBridge:
    def __init__(
        self,
        settings_store: SettingsStore,
        key_store: ApiKeyStore,
        client: GeminiClient,
        logger,
    ) -> None:
        self.settings_store = settings_store
        self.key_store = key_store
        self.client = client
        self.logger = logger
        self.runner: BatchRunner | None = None

    def get_initial_state(self) -> dict[str, Any]:
        ensure_app_dirs()
        settings = self.settings_store.load()
        return {
            "settings": settings.to_dict(),
            "key": self.key_store.status(),
            "model": MODEL_NAME,
            "outputRoot": str(output_root()),
            "logsDir": str(logs_dir()),
            "defaultBatchName": self.default_batch_name(),
            "imagePriceUsd": IMAGE_OUTPUT_PRICE_USD,
        }

    def default_batch_name(self) -> str:
        return datetime.now().strftime("Batch %Y-%m-%d %H-%M")

    def parse_text_prompts(self, text: str) -> dict[str, Any]:
        prompts = parse_prompt_lines(text or "")
        return {
            "ok": True,
            "prompts": prompts,
            "count": len(prompts),
            "preview": preview_prompts(prompts),
        }

    def parse_csv(self, content: str) -> dict[str, Any]:
        try:
            columns = parse_csv_columns(content or "")
        except ValueError as exc:
            return {"ok": False, "message": str(exc)}
        prompts = parse_csv_prompts(content or "", columns[0])
        return {
            "ok": True,
            "columns": columns,
            "selectedColumn": columns[0],
            "prompts": prompts,
            "count": len(prompts),
            "preview": preview_prompts(prompts),
        }

    def parse_csv_column(self, content: str, column: str) -> dict[str, Any]:
        try:
            prompts = parse_csv_prompts(content or "", column or "")
        except ValueError as exc:
            return {"ok": False, "message": str(exc)}
        return {
            "ok": True,
            "prompts": prompts,
            "count": len(prompts),
            "preview": preview_prompts(prompts),
        }

    def save_settings(self, payload: dict[str, Any]) -> dict[str, Any]:
        threshold = payload.get("warning_threshold", 20)
        enabled = payload.get("warning_enabled", True)
        try:
            settings = self.settings_store.update_warning(bool(enabled), int(threshold))
        except (TypeError, ValueError):
            settings = self.settings_store.update_warning(bool(enabled), 20)
        return {"ok": True, "settings": settings.to_dict()}

    def test_api_key(self, api_key: str | None = None) -> dict[str, Any]:
        key = (api_key or self.key_store.get_key() or "").strip()
        if not key:
            return {"ok": False, "message": "Gemini API key required."}
        try:
            self.client.preflight(key)
        except GeminiApiError as exc:
            return {"ok": False, "message": exc.friendly_message}
        return {"ok": True, "message": "API key works."}

    def save_api_key(self, api_key: str) -> dict[str, Any]:
        key = (api_key or "").strip()
        if not key:
            return {"ok": False, "message": "Gemini API key required."}
        test = self.test_api_key(key)
        if not test["ok"]:
            return test
        result = self.key_store.save_key(key)
        return {
            "ok": True,
            "message": result.get("message", "API key saved."),
            "remembered": result.get("remembered", False),
            "key": self.key_store.status(),
        }

    def forget_api_key(self) -> dict[str, Any]:
        self.key_store.forget_key()
        return {"ok": True, "key": self.key_store.status()}

    def estimate_cost(self, prompt_count: int, images_per_prompt: int) -> dict[str, Any]:
        total = max(0, int(prompt_count)) * max(1, int(images_per_prompt))
        return {
            "ok": True,
            "totalImages": total,
            "estimatedCost": estimate_output_cost(total),
            "imagePriceUsd": IMAGE_OUTPUT_PRICE_USD,
        }

    def start_batch(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.runner and self.runner.is_running():
            return {"ok": False, "message": "A batch is already running."}

        prompts = payload.get("prompts", [])
        if not isinstance(prompts, list):
            prompts = []
        prompts = [str(prompt).strip() for prompt in prompts if str(prompt).strip()]
        if not prompts:
            return {"ok": False, "message": "Add at least one prompt to generate images."}

        try:
            images_per_prompt = int(payload.get("imagesPerPrompt", 1))
        except (TypeError, ValueError):
            images_per_prompt = 1
        images_per_prompt = min(10, max(1, images_per_prompt))

        api_key = self.key_store.get_key()
        if not api_key:
            return {
                "ok": False,
                "code": "missing_api_key",
                "message": "Gemini API key required.",
            }

        try:
            self.client.preflight(api_key)
        except GeminiApiError as exc:
            return {"ok": False, "message": exc.friendly_message}

        default_name = self.default_batch_name()
        batch_name = sanitize_batch_name(str(payload.get("batchName") or ""), default_name)
        request = BatchRequest(
            batch_name=batch_name,
            prompts=prompts,
            images_per_prompt=images_per_prompt,
            output_root=output_root(),
        )
        self.runner = BatchRunner(
            request=request,
            api_key=api_key,
            client=self.client,
            settings_store=self.settings_store,
            logger=self.logger,
        )
        self.runner.start()
        self.logger.info(
            "Started batch with %s prompts and %s images per prompt",
            len(prompts),
            images_per_prompt,
        )
        return {"ok": True, "batch": self.runner.snapshot()}

    def get_batch_status(self) -> dict[str, Any]:
        if not self.runner:
            return {"ok": True, "batch": None}
        return {"ok": True, "batch": self.runner.snapshot()}

    def cancel_batch(self) -> dict[str, Any]:
        if self.runner and self.runner.is_running():
            self.runner.cancel()
            return {"ok": True, "message": "Cancelling batch."}
        return {"ok": True, "message": "No batch is running."}

    def get_recent_batches(self) -> dict[str, Any]:
        settings = self.settings_store.load()
        return {"ok": True, "recent": settings.recent_batches}

    def open_folder(self, path: str) -> dict[str, Any]:
        folder = Path(path)
        if not folder.exists():
            return {"ok": False, "message": "Folder does not exist."}
        try:
            os.startfile(str(folder))  # type: ignore[attr-defined]
        except Exception:
            return {"ok": False, "message": "Could not open folder."}
        return {"ok": True}

    def open_logs_folder(self) -> dict[str, Any]:
        logs_dir().mkdir(parents=True, exist_ok=True)
        return self.open_folder(str(logs_dir()))

    def close_requested(self) -> dict[str, Any]:
        if self.runner and self.runner.is_running():
            return {"ok": True, "running": True}
        return {"ok": True, "running": False}
