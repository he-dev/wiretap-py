from collections.abc import Mapping
from typing import Any


def merge_properties(*args: Mapping[str, Any], **kwargs: Any) -> dict[str, Any]:
    """Merges mappings recursively, applying positional mappings in order and keywords last.

    At each key, merge two mappings and otherwise take the later value.
    """
    properties: dict[str, Any] = {}
    for mapping in (*args, kwargs):
        if not isinstance(mapping, Mapping):
            raise TypeError("Positional properties must be mappings")
        for key, value in mapping.items():
            previous = properties.get(key)
            if isinstance(previous, Mapping) and isinstance(value, Mapping):
                value = merge_properties(previous, value)
            properties[key] = value
    return properties
