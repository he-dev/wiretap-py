from collections.abc import Mapping
from typing import Any

from wiretap.data.extra import Extra
from wiretap.util.format_data import USE_FORMAT_MAP


def wire(*args: Mapping[str, Any], **kwargs) -> Extra:
    """Combines event-specific fields and enables Wiretap's brace interpolation."""
    fields = Extra({USE_FORMAT_MAP: True})
    for arg in args:
        fields |= arg
    fields |= Extra(properties=kwargs)
    return fields
