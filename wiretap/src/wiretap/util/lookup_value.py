from collections.abc import Mapping


def lookup_value(source: Mapping[str, object], key: str) -> object:
    """Searches a value from a nested mapping.

    Args:
        source: The mapping to start the lookup from.
        key: A dotted selector such as `activity.event`.

    Returns:
        The value at `key`, which may be `None`.

    Raises:
        KeyError: If a segment cannot be resolved. The error marks the first unmatched segment with `!`.
    """
    keys = tuple(key.split("."))
    value: object = source
    for index, part in enumerate(keys):
        try:
            if not isinstance(value, Mapping):
                raise KeyError(part)
            value = value[part]
        except KeyError:
            matched = ".".join(keys[:index])
            remaining = ".".join(keys[index:])
            raise KeyError(f'Partial key match for "{matched}!{remaining}"') from None
    return value
