class APIError(Exception):
    """Base exception for API communication errors."""


class APIConnectionError(APIError):
    """The backend could not be reached."""


class APITimeoutError(APIError):
    """The API request exceeded its timeout."""


class APIResponseError(APIError):
    """The backend returned an unsuccessful HTTP status."""

    def __init__(self, status_code: int, message: str = "Request failed") -> None:
        self.status_code = status_code
        super().__init__(f"{message} (HTTP {status_code})")


class APIValidationError(APIError):
    """The API response does not match the expected schema."""


class ScheduleOverlap(APIResponseError):
    """An event requires explicit confirmation."""
