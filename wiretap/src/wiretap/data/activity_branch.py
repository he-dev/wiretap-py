from typing import Final

from wiretap.data.extra import Extra


def branch(value: str) -> Extra:
    """Creates ``activity.branch`` ``Extra``."""
    return Extra.from_path("activity.branch", value)


UNSET: Final[Extra] = branch("unset")
