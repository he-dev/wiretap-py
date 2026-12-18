from typing import Final

from wiretap.data.extra import Extra


def story(value: str) -> Extra:
    """Creates ``activity.story`` ``Extra``."""
    return Extra.from_path("activity.story", value)


BASELINE: Final[Extra] = story("baseline")
INTERNAL: Final[Extra] = story("internal")
METADATA: Final[Extra] = story("metadata")
STRANGER: Final[Extra] = story("stranger")
