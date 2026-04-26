from __future__ import annotations

import base64
import json
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

MODEL_NAME = "gemini-2.5-flash-image"
API_BASE = "https://generativelanguage.googleapis.com/v1beta"


@dataclass
class GeminiApiError(Exception):
    friendly_message: str
    retryable: bool = True
    status_code: int | None = None

    def __str__(self) -> str:
        return self.friendly_message


class GeminiClient:
    def preflight(self, api_key: str, timeout: int = 15) -> None:
        url = self._url(f"/models/{MODEL_NAME}")
        self._request("GET", url, api_key=api_key, timeout=timeout)

    def generate_image(self, api_key: str, prompt: str, timeout: int = 180) -> bytes:
        url = self._url(f"/models/{MODEL_NAME}:generateContent")
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": prompt}],
                }
            ],
            "generationConfig": {
                "responseModalities": ["Image"],
            },
        }
        data = self._request("POST", url, payload, api_key=api_key, timeout=timeout)
        image_data = self._extract_image_data(data)
        if not image_data:
            raise GeminiApiError(
                "Google returned a response without image data.", retryable=True
            )
        try:
            return base64.b64decode(image_data)
        except Exception as exc:
            raise GeminiApiError(
                "Google returned image data that could not be decoded.",
                retryable=True,
            ) from exc

    def _url(self, path: str) -> str:
        return f"{API_BASE}{path}"

    def _request(
        self,
        method: str,
        url: str,
        payload: dict[str, Any] | None = None,
        api_key: str | None = None,
        timeout: int = 60,
    ) -> dict[str, Any]:
        body = None
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["x-goog-api-key"] = api_key
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(url, data=body, headers=headers, method=method)

        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            raise self._http_error(exc) from exc
        except (urllib.error.URLError, TimeoutError, socket.timeout) as exc:
            raise GeminiApiError(
                "No internet connection. Check your connection and try again.",
                retryable=True,
            ) from exc

        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise GeminiApiError(
                "Google returned a response the app could not read.", retryable=True
            ) from exc

    def _http_error(self, exc: urllib.error.HTTPError) -> GeminiApiError:
        message = ""
        try:
            raw = exc.read().decode("utf-8")
            payload = json.loads(raw)
            message = payload.get("error", {}).get("message", "")
        except Exception:
            message = ""

        status = exc.code
        lower_message = message.lower()
        if status in {401, 403} or "api key" in lower_message:
            return GeminiApiError(
                "This Gemini API key did not work. Check that it is copied correctly and that Gemini API access is enabled.",
                retryable=False,
                status_code=status,
            )
        if status == 429:
            return GeminiApiError(
                "Google rate limit reached. Retrying when possible.",
                retryable=True,
                status_code=status,
            )
        if status == 400:
            return GeminiApiError(
                "Google rejected the request. Please review the prompt and try again.",
                retryable=False,
                status_code=status,
            )
        if 500 <= status <= 599:
            return GeminiApiError(
                "Google had a temporary server error. Retrying when possible.",
                retryable=True,
                status_code=status,
            )
        return GeminiApiError(
            message or "Google returned an API error.",
            retryable=False,
            status_code=status,
        )

    def _extract_image_data(self, payload: dict[str, Any]) -> str | None:
        for candidate in payload.get("candidates", []):
            content = candidate.get("content", {})
            for part in content.get("parts", []):
                inline_data = part.get("inlineData") or part.get("inline_data")
                if not inline_data:
                    continue
                mime_type = inline_data.get("mimeType") or inline_data.get("mime_type")
                if mime_type and mime_type.startswith("image/"):
                    return inline_data.get("data")
        return None
