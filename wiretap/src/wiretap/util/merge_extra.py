from collections.abc import Mapping
from typing import Any


def merge_extra(
        first_extra: Mapping[str, Any],
        scope_extra: Mapping[str, Any],
        event_extra: Mapping[str, Any],
) -> dict[str, Any]:
    """Extend root mappings and keep the supplied values under properties."""

    # core: Event-extra can overwrite scope-extra.
    second_extra = {**scope_extra, **event_extra}
    extra = dict(first_extra)

    for root_key, root_value in first_extra.items():
        # core: Only an existing root mapping can be extended.
        if not isinstance(root_value, Mapping):
            continue

        # core: Other extra (scope & event) are mergeable only when they are mappings.
        # {"activity": {"story": "billing"}} <-- yes
        # {"activity": "billing"} <-- no
        merge_values = second_extra.get(root_key)
        if not isinstance(merge_values, Mapping):
            continue

        extra[root_key] = dict(root_value)
        for merge_key, merge_value in merge_values.items():
            extra[root_key].setdefault(merge_key, merge_value)

    # core: Put remaining extra values under properties.
    extra["properties"] = {**second_extra, **first_extra["properties"]}
    return extra
