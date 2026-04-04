from __future__ import annotations

from typing import Any


def success_response(*, status: str, data: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": status,
        "data": data,
        "error": None,
    }


def error_response(*, code: str, message: str) -> dict[str, Any]:
    return {
        "status": "error",
        "data": None,
        "error": {
            "code": code,
            "message": message,
        },
    }
