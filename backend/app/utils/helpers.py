"""Shared backend utility functions and standard API response helpers."""

import json
from typing import Any


def build_response(
    success: bool,
    message: str,
    data: Any = None,
) -> dict[str, Any]:
    """Return the standard SpendSense JSON response envelope."""
    return {
        "success": success,
        "message": message,
        "data": data if data is not None else {},
    }


def parse_flags_json(raw_flags: str | None) -> list[dict[str, Any]]:
    """Safely deserialize stored policy flags JSON text into a list."""
    if not raw_flags:
        return []
    try:
        parsed = json.loads(raw_flags)
        return parsed if isinstance(parsed, list) else []
    except (ValueError, TypeError):
        return []


def dump_flags_json(flags: list[dict[str, Any]]) -> str:
    """Serialize a list of policy flag dictionaries to JSON text."""
    return json.dumps(flags or [])
