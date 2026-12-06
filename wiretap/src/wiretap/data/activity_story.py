from typing import Final

BASELINE: Final[str] = "baseline"
INTERNAL: Final[str] = "internal"
METADATA: Final[str] = "metadata"
STRANGER: Final[str] = "stranger"


def story(value: str) -> dict[str, dict[str, str]]:
    """Returns a story value as activity metadata."""
    return {"activity": {"story": value}}
