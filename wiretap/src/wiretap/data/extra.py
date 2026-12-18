from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class Extra(dict[Any, Any]):
    """Merges nested logging fields recursively, giving later values precedence."""

    @classmethod
    def from_path(cls, path: str, value: object) -> Extra:
        """Creates nested fields from a dotted path."""
        key, *parts = path.split(".")
        for part in reversed(parts):
            value = {part: value}
        return cls({key: value})

    def __or__(self, other: Any) -> Extra:
        if not isinstance(other, Mapping):
            return NotImplemented
        merged = Extra(self)
        merged |= other
        return merged

    def __ror__(self, other: Any) -> Extra:
        if not isinstance(other, Mapping):
            return NotImplemented
        merged = Extra(other)
        merged |= self
        return merged

    def __ior__(self, other: Any) -> Extra:
        if not isinstance(other, Mapping):
            other = dict(other)
        for key, value in other.items():
            current = self.get(key)
            if isinstance(current, Mapping) and isinstance(value, Mapping):
                nested = Extra(current)
                nested |= value
                value = nested
            self[key] = value
        return self


def extra(key: str, value: object) -> Extra:
    """Creates a custom property from a dotted path under ``properties``."""
    return Extra.from_path(f"properties.{key}", value)
