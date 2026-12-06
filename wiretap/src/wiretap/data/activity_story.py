from typing import Final

BASELINE: Final[dict[str, dict[str, str]]] = {"activity": {"story": "baseline"}}
INTERNAL: Final[dict[str, dict[str, str]]] = {"activity": {"story": "internal"}}
METADATA: Final[dict[str, dict[str, str]]] = {"activity": {"story": "metadata"}}
STRANGER: Final[dict[str, dict[str, str]]] = {"activity": {"story": "stranger"}}


def story(value: str) -> dict[str, dict[str, str]]:
    """Returns a story value as activity metadata."""
    return {"activity": {"story": value}}
