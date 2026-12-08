from collections.abc import Mapping
from typing import Any

from wiretap.util.merge_properties import merge_properties


def merge_extra(
        first_extra: Mapping[str, Any],
        scope_extra: Mapping[str, Any],
        event_extra: Mapping[str, Any],
) -> dict[str, Any]:
    """Extend root mappings and put the remaining values under properties."""

    # core: Event-extra can overwrite scope-extra.
    other_extra = merge_properties(scope_extra, event_extra)
    extra = dict(first_extra)

    for root_key, root_value in first_extra.items():
        # core: Only an existing root mapping can be extended.
        if not isinstance(root_value, Mapping):
            continue

        # core: Other extra (scope & event) are mergeable only when they are mappings.
        # {"activity": {"story": "billing"}} <-- yes
        # {"activity": "billing"} <-- no
        merge_values = other_extra.get(root_key)
        if not isinstance(merge_values, Mapping):
            continue

        # core: Copy both mappings before moving fields so the inputs stay intact.
        other_extra[root_key] = dict(merge_values)
        extra[root_key] = dict(root_value)

        # core: Pop each field from other_extra that has been added to the root, otherwise will end up with duplicates in properties.
        for merge_key in merge_values:
            if merge_key not in root_value:
                extra[root_key][merge_key] = other_extra[root_key].pop(merge_key)

        # core: Drop the root key when nothing is left to put under properties.
        if not other_extra[root_key]:
            other_extra.pop(root_key)

    # core: Put remaining extra values under properties.
    extra["properties"] = {**other_extra, **first_extra["properties"]}
    return extra
