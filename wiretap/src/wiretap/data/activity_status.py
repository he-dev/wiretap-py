from typing import Final

from wiretap.data.extra import Extra


def status(value: str) -> Extra:
    """Creates an extra field for ``activity.status``."""
    return Extra.from_path("activity.status", value)


ENDED: Final[Extra] = status("ended")
