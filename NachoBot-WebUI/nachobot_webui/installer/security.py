from __future__ import annotations

from collections.abc import Mapping
from typing import Any

SENSITIVE_KEYS = {
    "api_key",
    "token",
    "discord_token",
    "bili_jct",
    "sessdata",
    "buvid3",
    "buvid4",
    "dede_user_id",
    "password",
    "secret",
}


def is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return lowered in SENSITIVE_KEYS or lowered.endswith("_token") or lowered.endswith("_key")


def mask_value(value: Any) -> Any:
    if value is None or value == "":
        return value
    text = str(value)
    if len(text) <= 8:
        return "********"
    return f"{text[:3]}***{text[-3:]}"


def mask_sensitive(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            key: mask_value(item) if is_sensitive_key(str(key)) else mask_sensitive(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [mask_sensitive(item) for item in value]
    return value
