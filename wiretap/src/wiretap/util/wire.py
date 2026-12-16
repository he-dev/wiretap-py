from collections.abc import Mapping
from typing import Any

from wiretap.util.format_data import USE_FORMAT_MAP
from wiretap.util.merge_extra import merge_extra


def wire(*args: Mapping[str, Any], **kwargs) -> dict[str, Any]:
    """Combines event-specific fields and enables Wiretap's brace interpolation."""
    for arg in args:
        match arg:
            case {"properties": Mapping() as properties} if not properties:
                raise ValueError(f"Positional arg \"{arg}\" is empty.")

    return merge_extra({USE_FORMAT_MAP: True}, *args, {"properties": kwargs})
