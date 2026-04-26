from __future__ import annotations

import sys

from .bridge import AppBridge
from .credentials import ApiKeyStore
from .gemini import GeminiClient
from .logging_config import configure_logging
from .paths import ensure_app_dirs, resource_path
from .settings import SettingsStore


def main() -> None:
    ensure_app_dirs()
    logger = configure_logging()
    bridge = AppBridge(
        settings_store=SettingsStore(),
        key_store=ApiKeyStore(),
        client=GeminiClient(),
        logger=logger,
    )

    try:
        import webview
    except Exception as exc:
        logger.exception("pywebview is not installed")
        raise SystemExit(
            "pywebview is required. Install dependencies with: pip install -r requirements.txt"
        ) from exc

    html_path = resource_path("ui/index.html")
    if not html_path.exists():
        logger.error("UI file missing: %s", html_path)
        raise SystemExit(f"UI file missing: {html_path}")

    window = webview.create_window(
        "Bulk Image Generator",
        html_path.as_uri(),
        js_api=bridge,
        width=1180,
        height=780,
        min_size=(920, 640),
        confirm_close=False,
        localization={
            "global.quitConfirmation": "Current job is not finished. Closing will stop unfinished images. Are you sure you want to leave?"
        },
    )
    if window is not None:
        def on_closing(window):
            window.confirm_close = bool(bridge.runner and bridge.runner.is_running())

        window.events.closing += on_closing

    logger.info("App started")
    webview.start(debug="--debug" in sys.argv)


if __name__ == "__main__":
    main()
