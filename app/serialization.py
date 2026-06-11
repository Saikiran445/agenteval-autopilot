"""Serialization helpers for API responses."""

from dataclasses import fields, is_dataclass
from typing import Any


def to_dict(value: Any) -> Any:
    if is_dataclass(value):
        data = {field.name: to_dict(getattr(value, field.name)) for field in fields(value)}
        if hasattr(value, "pass_rate"):
            data["pass_rate"] = value.pass_rate
        return data
    if isinstance(value, list):
        return [to_dict(item) for item in value]
    if isinstance(value, dict):
        return {key: to_dict(item) for key, item in value.items()}
    return value
