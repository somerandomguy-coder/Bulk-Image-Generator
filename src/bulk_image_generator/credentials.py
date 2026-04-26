from __future__ import annotations

SERVICE_NAME = "Bulk Image Generator"
ACCOUNT_NAME = "gemini_api_key"


class ApiKeyStore:
    def __init__(self) -> None:
        self._session_key: str | None = None
        try:
            import keyring  # type: ignore
        except Exception:
            keyring = None
        self._keyring = keyring

    def get_key(self) -> str | None:
        if self._session_key:
            return self._session_key
        if not self._keyring:
            return None
        try:
            return self._keyring.get_password(SERVICE_NAME, ACCOUNT_NAME)
        except Exception:
            return None

    def status(self) -> dict[str, object]:
        remembered = False
        if self._keyring:
            try:
                remembered = bool(
                    self._keyring.get_password(SERVICE_NAME, ACCOUNT_NAME)
                )
            except Exception:
                remembered = False
        return {
            "has_key": bool(self.get_key()),
            "remembered": remembered,
            "keyring_available": bool(self._keyring),
        }

    def save_key(self, api_key: str) -> dict[str, object]:
        clean_key = api_key.strip()
        self._session_key = clean_key
        if not self._keyring:
            return {
                "remembered": False,
                "message": "The key works for this session, but this system could not store it securely.",
            }
        try:
            self._keyring.set_password(SERVICE_NAME, ACCOUNT_NAME, clean_key)
        except Exception:
            return {
                "remembered": False,
                "message": "The key works for this session, but Windows Credential Manager could not save it.",
            }
        return {
            "remembered": True,
            "message": "API key saved on this computer.",
        }

    def forget_key(self) -> dict[str, object]:
        self._session_key = None
        if self._keyring:
            try:
                self._keyring.delete_password(SERVICE_NAME, ACCOUNT_NAME)
            except Exception:
                pass
        return {"forgot": True}
