from __future__ import annotations

from dataclasses import dataclass


ERROR_CODES = {
    "API_KEY_INVALID",
    "RATE_LIMITED",
    "MODEL_NOT_FOUND",
    "CONTEXT_TOO_LONG",
    "PROVIDER_OFFLINE",
    "TOOL_BLOCKED",
    "FILE_OUTSIDE_DIR",
    "TIMEOUT",
    "UNKNOWN",
}


@dataclass
class ButterCodeError(Exception):
    code: str
    message: str
    suggestion: str = "Try again or switch model provider in settings."
    status_code: int = 400

    def __post_init__(self) -> None:
        if self.code not in ERROR_CODES:
            self.code = "UNKNOWN"
        super().__init__(self.message)

    def __str__(self) -> str:
        if self.message:
            return f"{self.code}: {self.message}"
        return self.code

    def to_dict(self) -> dict[str, object]:
        return {
            "error": True,
            "code": self.code,
            "message": self.message,
            "suggestion": self.suggestion,
        }


def map_status_to_error(status_code: int, detail: str = "") -> ButterCodeError:
    if status_code == 401:
        return ButterCodeError(
            code="API_KEY_INVALID",
            message="Your API key appears to be invalid.",
            suggestion="Update your provider API key in ButterCode config.",
            status_code=401,
        )
    if status_code == 429:
        return ButterCodeError(
            code="RATE_LIMITED",
            message="You've hit the rate limit. Wait 60 seconds.",
            suggestion="Switch to a different provider in settings.",
            status_code=429,
        )
    if status_code == 404:
        return ButterCodeError(
            code="MODEL_NOT_FOUND",
            message="The configured model was not found.",
            suggestion="Choose a valid model for your selected provider.",
            status_code=404,
        )

    return ButterCodeError(
        code="UNKNOWN",
        message=detail or "An unexpected provider error occurred.",
        suggestion="Check logs and provider status, then retry.",
        status_code=500,
    )


def build_error_response(code: str, message: str, suggestion: str, status_code: int = 400) -> tuple[dict[str, object], int]:
    err = ButterCodeError(code=code, message=message, suggestion=suggestion, status_code=status_code)
    return err.to_dict(), err.status_code
