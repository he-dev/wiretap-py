from collections.abc import Mapping


def merge_extra(*extras: Mapping[str, object]) -> dict[str, object]:
    """Merges mappings in order.

    At each key, merges two mappings recursively or takes the later value.
    """
    merged: dict[str, object] = {}
    for extra in extras:
        for key, next_value in extra.items():
            current = merged.get(key)
            # core: Adds next_value to the current-dict or updates it.
            if isinstance(current, Mapping) and isinstance(next_value, Mapping):
                next_value = merge_extra(current, next_value)
            merged[key] = next_value
    return merged
