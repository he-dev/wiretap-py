from typing import Final


def story(value: str) -> dict:
    """Returns a story value as activity metadata."""
    return {"activity": {"story": value}}


BASELINE: Final[dict] = story("baseline")
INTERNAL: Final[dict] = story("internal")
METADATA: Final[dict] = story("metadata")
STRANGER: Final[dict] = story("stranger")
