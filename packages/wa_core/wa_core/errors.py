"""Custom errors for wa_core."""


class WaCoreError(Exception):
    """Base error for wa_core."""


class WaApiError(WaCoreError):
    """Raised when the WhatsApp API returns an error response."""

    def __init__(self, status_code: int, message: str, payload: dict | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload or {}
